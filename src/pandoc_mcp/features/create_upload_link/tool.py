"""
MCP Tool: Create Upload Link
"""

from typing import Annotated

from fastmcp import FastMCP
from fastmcp.tools import ToolResult
from pydantic import Field

from ...errors import LimitExceeded, NeedsHttp
from ...pandoc_service import PandocService
from ...replies import UploadLinkReply, output_schema
from ...results import finish, tool_errors


def register_tool(mcp: FastMCP, pandoc: PandocService) -> None:
    @mcp.tool(output_schema=output_schema(UploadLinkReply))
    async def create_upload_link(
        max_files: Annotated[
            int, Field(description="How many files the link accepts", ge=1)
        ] = 5,
    ) -> ToolResult:
        """
        Get a short-lived link for uploading files to this server

        Use it when you need a file you cannot pass inline: one the user has, or one on your
        shell's filesystem. The link works for a few minutes and a limited number of files,
        and only for uploading. Give it to the user to open in a browser, or upload with curl.
        Then call check_upload with the returned upload_id to get the document ids.
        """
        with tool_errors("create_upload_link") as call:
            if pandoc.uploads is None:
                raise NeedsHttp("Upload links need the HTTP server. On this local server, pass "
                                "input_path instead.")
            limit = pandoc.config.upload_link_max_files
            if max_files > limit:
                raise LimitExceeded(f"max_files can be at most {limit}", limit=limit)
            token, grant = pandoc.uploads.create(max_files)

            url = f"{pandoc.store.public_base_url}/upload/{token}"
            minutes = pandoc.uploads.ttl_s / 60
            text = "\n".join([
                f"Upload link (valid {minutes:g} min, up to {max_files} file(s), upload only):",
                url,
                "",
                "Browser: open the link and drop the files.",
                f"Shell: curl -F file=@first.png -F file=@second.png {url}",
                "",
                f"Then call check_upload with upload_id {grant.upload_id} "
                "(wait_s waits for the files to arrive).",
            ])
            call.result = ToolResult(
                content=text,
                structured_content=UploadLinkReply(
                    upload_url=url,
                    upload_id=grant.upload_id,
                    expires_in_s=pandoc.uploads.ttl_s,
                    max_files=max_files,
                ).structured(),
            )
        return finish(call, "create_upload_link")
