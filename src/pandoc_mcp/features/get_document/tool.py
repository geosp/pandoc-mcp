"""
MCP Tool: Get Document
"""

from typing import Annotated

from fastmcp import FastMCP
from fastmcp.tools import ToolResult
from pydantic import Field

from ...pandoc_service import PandocService
from ...replies import GetDocumentReply, output_schema
from ...results import document_result, finish, tool_errors
from ...runner import is_text_document


def register_tool(mcp: FastMCP, pandoc: PandocService) -> None:
    @mcp.tool(output_schema=output_schema(GetDocumentReply))
    async def get_document(
        document: Annotated[
            str | None,
            Field(description="Document id or URL from this server; leave empty for the latest"),
        ] = None,
        inline: Annotated[
            bool,
            Field(description="Return the content in this response (text, or an embedded "
                              "base64 file)"),
        ] = True,
    ) -> ToolResult:
        """
        Fetch a stored document again, with how it was produced

        Returns its id, URL and metadata (source, formats, assets, warnings), and its content
        inline when small enough. Use it to retrieve an uploaded file or an earlier result.
        """
        with tool_errors("get_document") as call:
            stored, metadata, data = pandoc.get_document(document)
            is_text = is_text_document(stored.extension, metadata.get("output_format"))
            text = data.decode("utf-8", "replace") if is_text else None
            summary = [f"Document {stored.id}: {stored.filename} ({stored.size} bytes)",
                       f"Download: {stored.url}"]
            summary += [f"{key}: {value}" for key, value in metadata.items() if value]
            call.result = document_result(pandoc.config, stored, data, text, summary,
                                          GetDocumentReply, {"metadata": metadata}, inline)
        return finish(call, "get_document")
