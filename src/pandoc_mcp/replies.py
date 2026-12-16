"""
Every tool's reply as a model: what the tools build and what they advertise

- Each tool builds its structured content through its model, so a builder can't emit a stray
  key (top-level models forbid unknown keys) or a wrongly typed value.
- `output_schema(Model)` is the schema a tool advertises: the model's own, but open to added
  keys (no `additionalProperties: false`), so a key added in a later release still validates
  against a schema a client cached from this one.
- Replies dump with `structured()`: every key is present, nulls included, as before typed
  contracts. Stored metadata dumps only the keys that `meta.json` holds.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

InlineContent = Literal["text", "resource", "none"]
NotInlineReason = Literal["not_requested", "too_large"]


class _Reply(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def structured(self) -> dict[str, Any]:
        """The structured content of a tool result"""
        return self.model_dump(mode="json")


class DocumentReply(_Reply):
    """A stored document, as convert_document and get_document return it"""

    id: str = Field(description="The document id; pass it as `document` or in `resources`")
    url: str = Field(description="Download URL; works without the server token, so treat it "
                                 "as a shared secret")
    filename: str = Field(description="The stored file name")
    mime_type: str = Field(description="The document's MIME type")
    size: int = Field(description="Size in bytes")
    inline_content: InlineContent = Field(
        description="How the document came back in this result: `text` (content[1] is the "
                    "text), `resource` (content[1] is an embedded base64 resource) or `none` "
                    "(only the URL)")
    not_inline_reason: NotInlineReason | None = Field(
        description="Why the document is not inline: `not_requested` (inline=false) or "
                    "`too_large` (above the server's inline limit for text or binary output); "
                    "null when it is inline")


class ConvertReply(DocumentReply):
    """The result of convert_document"""

    format: str = Field(description="The pandoc output format written")
    warnings: list[str] = Field(description="Pandoc's warnings, one line each; also mermaid "
                                            "diagrams that failed to render")
    saved_to: str | None = Field(description="Where output_path saved a copy (local stdio "
                                             "servers only); null otherwise")


class DocumentMetadata(BaseModel):
    """How a stored document was made (its meta.json); keys a later release adds pass through"""

    model_config = ConfigDict(extra="allow")

    created: str | None = Field(None, description="When it was stored, ISO 8601 UTC")
    tool: str | None = Field(None, description="What stored it: `convert_document` or `upload`")
    source: str | None = Field(None, description="What the conversion read: contents, "
                                                 "contents_base64, a document id or input_path")
    input_format: str | None = Field(None, description="The pandoc input format")
    output_format: str | None = Field(None, description="The pandoc output format")
    format: str | None = Field(None, description="An upload's format guessed from its "
                                                 "extension; null when unknown")
    upload_id: str | None = Field(None, description="The upload link's upload_id, for uploads")
    defaults: str | None = Field(None, description="The defaults asset used")
    reference_doc: str | None = Field(None, description="The reference document asset used")
    template: str | None = Field(None, description="The template asset used")
    filters: list[str] | None = Field(None, description="The filter assets used, in order")
    resources: list[str] | None = Field(None, description="File names of the resources "
                                                          "placed next to the input")
    mermaid: bool | None = Field(None, description="Whether mermaid diagrams were rendered")
    warnings: list[str] | None = Field(None, description="Pandoc's warnings for the conversion")


class GetDocumentReply(DocumentReply):
    """The result of get_document"""

    metadata: DocumentMetadata = Field(description="How the document was made; only the keys "
                                                   "stored for it are present")

    def structured(self) -> dict[str, Any]:
        return {**super().structured(),
                "metadata": self.metadata.model_dump(mode="json", exclude_unset=True)}


class AssetInfo(_Reply):
    name: str = Field(description="The name to pass to convert_document")
    description: str | None = Field(description="The asset's first comment line; null if none")


class ListAssetsReply(_Reply):
    """The result of list_assets"""

    pandoc_version: str | None = Field(description="The pandoc version; null if unknown")
    pdf_engine: str = Field(description="The engine used for PDF output")
    mermaid: bool = Field(description="Whether mermaid diagrams are rendered")
    filters: list[AssetInfo] = Field(description="Filters, for `filters`")
    defaults: list[AssetInfo] = Field(description="Defaults files, for `defaults`")
    reference_docs: list[AssetInfo] = Field(description="Reference documents (docx, odt, "
                                                        "pptx styles), for `reference_doc`")
    templates: list[AssetInfo] = Field(description="Templates, for `template`")


class UploadLinkReply(_Reply):
    """The result of create_upload_link"""

    upload_url: str = Field(description="The upload-only link to give the user, or to POST "
                                        "files to; it expires and stops after max_files files")
    upload_id: str = Field(description="Pass it to check_upload; it is not in the link")
    expires_in_s: float = Field(description="Seconds until the link expires")
    max_files: int = Field(description="How many files the link accepts")


class UploadedFile(_Reply):
    id: str = Field(description="The document id; pass it as `document` or in `resources`")
    filename: str = Field(description="The stored file name")
    size: int = Field(description="Size in bytes")
    url: str = Field(description="Download URL; treat it as a shared secret")


class UploadStatusReply(_Reply):
    """The result of check_upload"""

    files: list[UploadedFile] = Field(description="Files uploaded through the link so far")
    remaining: int = Field(description="How many more files the link accepts; 0 once expired")
    expired: bool = Field(description="Whether the link has expired")


def output_schema(model: type[BaseModel]) -> dict[str, Any]:
    """The schema a tool advertises: the model's, self-contained (every `$ref` inlined, as
    FastMCP sends it) and open to added keys"""
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})
    return _open(schema, defs)


def _open(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, list):
        return [_open(item, defs) for item in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        target = defs[node["$ref"].removeprefix("#/$defs/")]
        return _open({**target, **{k: v for k, v in node.items() if k != "$ref"}}, defs)
    return {key: _open(value, defs) for key, value in node.items()
            if not (key == "additionalProperties" and value is False)}
