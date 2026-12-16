# Tool contracts

pandoc-mcp's five tools have typed, versioned contracts, so a program can call them without an
LLM reading prose. Each tool advertises an `outputSchema`, every success returns
`structuredContent` that validates against it, and every anticipated failure returns a stable
error code. The wire rules come from
[mcp-service-kit's CONTRACT.md](https://github.com/geosp/mcp-service-kit/blob/v0.4.0/docs/CONTRACT.md)
(v0.4.0); this page covers what is specific to pandoc. For a working program, see
[examples/contract_client.py](../examples/contract_client.py).

The reply and error tables are generated from the code by `scripts/gen_contract_docs.py`; the
test suite fails if they are out of date.

## Discovery and calling

The server advertises its tools in one of two modes (`MCP_TOOL_DISCOVERY`):

- **`dynamic` (the default):** `tools/list` shows only `search_tools`, `call_tool` and
  `get_instructions`. Search with a tool's exact name, which always ranks first; the entry
  carries its `inputSchema` and `outputSchema`. Run it with
  `call_tool {"name": "<tool>", "arguments": {...}}`. A direct `tools/call` of the tool's name
  also works.
- **`eager`:** `tools/list` shows the five tools with their schemas; call them directly.

The schemas are the same in both modes, and a proxied call returns what a direct call returns.
Only FastMCP's own protocol failures (an unknown tool, arguments that break the `inputSchema`)
are worded differently on the two paths; they are text-only and carry no code.

A client should detect the mode (is `search_tools` listed?), fetch the schema the matching way,
validate `structuredContent`, and branch on `isError` and `error.code`, never on text.

## Replies

Every success has `isError: false` and `structuredContent` shaped as below. Every listed key is
present, `null` where the table says it may be. `content[0]` is a human summary and is not part
of the contract. The advertised schemas allow keys a later release adds.

<!-- generated:replies -->
### `convert_document`

The result of convert_document

| Field | Type | Always present | Meaning |
| --- | --- | --- | --- |
| `id` | string | yes | The document id; pass it as `document` or in `resources` |
| `url` | string | yes | Download URL; works without the server token, so treat it as a shared secret |
| `filename` | string | yes | The stored file name |
| `mime_type` | string | yes | The document's MIME type |
| `size` | integer | yes | Size in bytes |
| `inline_content` | `text`, `resource`, `none` | yes | How the document came back in this result: `text` (content[1] is the text), `resource` (content[1] is an embedded base64 resource) or `none` (only the URL) |
| `not_inline_reason` | `not_requested`, `too_large` or null | yes | Why the document is not inline: `not_requested` (inline=false) or `too_large` (above the server's inline limit for text or binary output); null when it is inline |
| `format` | string | yes | The pandoc output format written |
| `warnings` | array of string | yes | Pandoc's warnings, one line each; also mermaid diagrams that failed to render |
| `saved_to` | string or null | yes | Where output_path saved a copy (local stdio servers only); null otherwise |

### `get_document`

The result of get_document

| Field | Type | Always present | Meaning |
| --- | --- | --- | --- |
| `id` | string | yes | The document id; pass it as `document` or in `resources` |
| `url` | string | yes | Download URL; works without the server token, so treat it as a shared secret |
| `filename` | string | yes | The stored file name |
| `mime_type` | string | yes | The document's MIME type |
| `size` | integer | yes | Size in bytes |
| `inline_content` | `text`, `resource`, `none` | yes | How the document came back in this result: `text` (content[1] is the text), `resource` (content[1] is an embedded base64 resource) or `none` (only the URL) |
| `not_inline_reason` | `not_requested`, `too_large` or null | yes | Why the document is not inline: `not_requested` (inline=false) or `too_large` (above the server's inline limit for text or binary output); null when it is inline |
| `metadata` | DocumentMetadata | yes | How the document was made; only the keys stored for it are present |
| `metadata.created` | string or null | no | When it was stored, ISO 8601 UTC |
| `metadata.tool` | string or null | no | What stored it: `convert_document` or `upload` |
| `metadata.source` | string or null | no | What the conversion read: contents, contents_base64, a document id or input_path |
| `metadata.input_format` | string or null | no | The pandoc input format |
| `metadata.output_format` | string or null | no | The pandoc output format |
| `metadata.format` | string or null | no | An upload's format guessed from its extension; null when unknown |
| `metadata.upload_id` | string or null | no | The upload link's upload_id, for uploads |
| `metadata.defaults` | string or null | no | The defaults asset used |
| `metadata.reference_doc` | string or null | no | The reference document asset used |
| `metadata.template` | string or null | no | The template asset used |
| `metadata.filters` | array of string or null | no | The filter assets used, in order |
| `metadata.resources` | array of string or null | no | File names of the resources placed next to the input |
| `metadata.mermaid` | boolean or null | no | Whether mermaid diagrams were rendered |
| `metadata.warnings` | array of string or null | no | Pandoc's warnings for the conversion |

### `list_assets`

The result of list_assets

| Field | Type | Always present | Meaning |
| --- | --- | --- | --- |
| `pandoc_version` | string or null | yes | The pandoc version; null if unknown |
| `pdf_engine` | string | yes | The engine used for PDF output |
| `mermaid` | boolean | yes | Whether mermaid diagrams are rendered |
| `filters` | array of AssetInfo | yes | Filters, for `filters` |
| `filters[].name` | string | yes | The name to pass to convert_document |
| `filters[].description` | string or null | yes | The asset's first comment line; null if none |
| `defaults` | array of AssetInfo | yes | Defaults files, for `defaults` |
| `defaults[].name` | string | yes | The name to pass to convert_document |
| `defaults[].description` | string or null | yes | The asset's first comment line; null if none |
| `reference_docs` | array of AssetInfo | yes | Reference documents (docx, odt, pptx styles), for `reference_doc` |
| `reference_docs[].name` | string | yes | The name to pass to convert_document |
| `reference_docs[].description` | string or null | yes | The asset's first comment line; null if none |
| `templates` | array of AssetInfo | yes | Templates, for `template` |
| `templates[].name` | string | yes | The name to pass to convert_document |
| `templates[].description` | string or null | yes | The asset's first comment line; null if none |

### `create_upload_link`

The result of create_upload_link

| Field | Type | Always present | Meaning |
| --- | --- | --- | --- |
| `upload_url` | string | yes | The upload-only link to give the user, or to POST files to; it expires and stops after max_files files |
| `upload_id` | string | yes | Pass it to check_upload; it is not in the link |
| `expires_in_s` | number | yes | Seconds until the link expires |
| `max_files` | integer | yes | How many files the link accepts |

### `check_upload`

The result of check_upload

| Field | Type | Always present | Meaning |
| --- | --- | --- | --- |
| `files` | array of UploadedFile | yes | Files uploaded through the link so far |
| `files[].id` | string | yes | The document id; pass it as `document` or in `resources` |
| `files[].filename` | string | yes | The stored file name |
| `files[].size` | integer | yes | Size in bytes |
| `files[].url` | string | yes | Download URL; treat it as a shared secret |
| `remaining` | integer | yes | How many more files the link accepts; 0 once expired |
| `expired` | boolean | yes | Whether the link has expired |
<!-- /generated:replies -->

## Inline or by URL

`convert_document` and `get_document` store the document on the server and return its `id` and
download `url`. Whether the document itself comes back in the result is in `inline_content`:

| `inline_content` | `content[1]` | When |
| --- | --- | --- |
| `text` | a text block with the document | text output (markdown, HTML, JSON, LaTeX, ...) of at most `PANDOC_MCP_MAX_INLINE_CHARS` (50,000) characters |
| `resource` | an embedded resource: base64 `blob` and `mimeType` | binary output (DOCX, PDF, ODT, EPUB, PPTX) of at most `PANDOC_MCP_MAX_INLINE_BYTES` (5 MB) |
| `none` | absent | `not_inline_reason` says why: `not_requested` (`inline: false`) or `too_large` |

Pass `inline: false` for large outputs: the result stays small and the document is fetched from
`url`. Download URLs work without the server's token, so treat them as shared secrets. Documents
are kept for `PANDOC_MCP_RETENTION_DAYS` (7) days; pass an `id` as `document` to convert it again
without resending it.

## Upload links

Files a client can't send inline (the user's own files, or files on an agent's filesystem) are
uploaded through a link, over HTTP only:

1. `create_upload_link {"max_files": n}` returns `upload_url` and `upload_id`. The link accepts
   up to `max_files` files (at most `PANDOC_MCP_UPLOAD_LINK_MAX_FILES`) for `expires_in_s`
   seconds, and only for uploading.
2. POST the files to `upload_url` as multipart field `file`, or give the link to a user to open in
   a browser. The server's token is never needed.
3. `check_upload {"upload_id": ..., "wait_s": 60}` lists the stored files; pass their `id`s as
   `document` or `resources`.

On a stdio server, `create_upload_link` fails with `needs_http`; pass `input_path` instead.

## Errors

A failure the server anticipates has `isError: true`, the message as `content[0]`, and
`structuredContent` holding an envelope:

```json
{"error": {"code": "input_too_large", "message": "Input is larger than 20971520 bytes",
           "details": {"limit_bytes": 20971520}}}
```

`details` is present only for the codes that list it, and holds only values the caller sent or
may see. FastMCP clients raise `ToolError` with the message, as before typed contracts.
`output_validation_failed` means the tool ran but its reply broke its own schema: reconcile the
payload in `details`, and don't retry blindly. A `conversion_timeout` may succeed on a smaller
input, and `limit_exceeded` for open upload links after waiting; most other codes need a changed
request. On a local stdio server, a `local_path_error` from `output_path` (and an
`internal_error`) can come after the document was stored: `get_document` with no id returns the
latest document, so check it before converting again.

<!-- generated:errors -->
| Code | Meaning |
| --- | --- |
| `invalid_arguments` | The arguments are wrong: a missing or extra input, invalid base64, an empty input, an input format that can't be told, a reference that isn't a document id or URL, a path where an asset name belongs, an unknown asset kind, a bad metadata key, an option that doesn't apply to the output format, or an output_path without a file name |
| `unsupported_format` | Pandoc cannot read or write the format (PDF is never readable) |
| `input_too_large` | The input, or the input and its resources, exceed the size limit; details.limit_bytes |
| `limit_exceeded` | A count limit: resources per conversion, files per upload link, or open upload links (wait for some to expire); details.limit |
| `document_not_found` | No stored document with that id (expired, or never stored), or none stored yet |
| `asset_not_found` | No asset of that kind and name; details.kind and details.available |
| `duplicate_resource` | Two resources have the same file name; details.filename |
| `local_paths_disabled` | input_path or output_path on a server that doesn't allow them (HTTP) |
| `input_file_not_found` | input_path names no file (local stdio servers) |
| `local_path_error` | input_path or output_path couldn't be read or written, e.g. permission denied (local stdio servers) |
| `needs_http` | Upload links need the HTTP server |
| `unknown_upload` | No upload with that upload_id: unknown, expired, or lost in a server restart |
| `conversion_failed` | Pandoc failed; the message has its error output, and details.hint a suggestion when one applies |
| `conversion_timeout` | Pandoc did not finish within the server's timeout |
| `internal_error` | A server fault; the message names only the tool and the exception class |
| `output_validation_failed` | The server's reply broke its own output schema (reported by mcp-service-kit); details holds the reply |
<!-- /generated:errors -->

## The JSON AST

`output_format: "json"` returns Pandoc's own document AST, inline as text (`mime_type`
`application/json`) or by URL. It names its version in `pandoc-api-version` (`[1, 23, 1, 2]` with
pandoc 3.12.1); a client that parses the AST should check it. The server does not wrap or
reinterpret the AST.

Fidelity limits: Pandoc cannot read PDF (`unsupported_format`). Converting DOCX, EPUB or HTML to
markdown or JSON keeps the structure and the text, but not page layout, styles or exact
formatting.

## Sandboxing and timeouts

- Over HTTP, pandoc runs with `--sandbox`, so a document can't read server files: a referenced
  local image is left out and listed in `warnings`. Images are embedded only when passed as
  `resources`.
- TeX runs confined (`openin_any=p`, `openout_any=p`, `shell_escape=f`): raw LaTeX that reads a
  file fails with `conversion_failed` and `details.hint`.
- Filters, defaults files, reference documents and templates are named assets from
  `list_assets`; a path fails with `invalid_arguments`, an unknown name with `asset_not_found`.
- Pandoc is killed after `PANDOC_MCP_TIMEOUT_S` (120) seconds: `conversion_timeout`.
- `input_path` and `output_path` work only on a local stdio server (`local_paths_disabled`
  otherwise). An operator can allow them over HTTP with `PANDOC_MCP_ALLOW_LOCAL_PATHS=true`,
  which also turns the sandbox off: the sandbox is on exactly when local paths are off.

## Versioning

The contract follows the package version. Within a major version, changes are additive: new
optional reply keys, new tools and new error codes. A client must ignore keys it doesn't know and
treat an unknown code like a generic failure. A key or code is never removed or given a new
meaning without a major version.

## Migrating to 0.2.0

0.2.0 is the first release with typed contracts, on mcp-service-kit v0.4.0.

- **Discovery (breaking for some clients):** dynamic discovery is the default, so `tools/list`
  shows only `search_tools`, `call_tool` and `get_instructions`. Clients that read the five tools
  from `tools/list` either move to `search_tools` → `call_tool`, or the operator sets
  `MCP_TOOL_DISCOVERY=eager`, which restores the old catalog.
- **New in every reply:** an `outputSchema` per tool, and `inline_content` and
  `not_inline_reason` on `convert_document` and `get_document`. Existing keys and text are
  unchanged.
- **Errors:** failures now carry `structuredContent.error.code`. The messages are unchanged, and
  FastMCP clients still raise `ToolError` with them. An unexpected server fault reports only
  `internal_error` and the exception class.
- **Logs:** uvicorn's access log is off and upload log lines no longer hold file names, so
  capability URLs stay out of the logs.

Rollback: if only the discovery change hurts, set `MCP_TOOL_DISCOVERY=eager` on 0.2.0. Otherwise
roll consumers that rely on the schemas or codes back first, then run the 0.1.0 image again
(`docker tag pandoc-mcp:0.1.0 pandoc-mcp:latest && docker compose up -d --no-build`). The
document store is unchanged, so no data step is needed either way.
