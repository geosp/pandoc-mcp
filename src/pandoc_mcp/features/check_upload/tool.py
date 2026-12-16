"""
MCP Tool: Check Upload
"""

import asyncio
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.tools import ToolResult
from pydantic import Field

from ...errors import UnknownUpload
from ...pandoc_service import PandocService
from ...replies import UploadStatusReply, output_schema
from ...results import finish, tool_errors

POLL_INTERVAL_S = 1.0


def register_tool(mcp: FastMCP, pandoc: PandocService) -> None:
    @mcp.tool(output_schema=output_schema(UploadStatusReply))
    async def check_upload(
        upload_id: Annotated[str, Field(description="upload_id from create_upload_link")],
        wait_s: Annotated[
            float,
            Field(description="Wait up to this many seconds for a first file to arrive",
                  ge=0, le=120),
        ] = 0,
    ) -> ToolResult:
        """
        List the files uploaded through a link from create_upload_link

        Returns each file's document id, name, size and URL. Pass the ids as `document` or
        `resources` to convert_document.
        """
        with tool_errors("check_upload") as call:
            uploads = pandoc.uploads
            grant = uploads.get(upload_id) if uploads else None
            if grant is None:
                raise UnknownUpload(f"Unknown or expired upload_id '{upload_id}'")

            loop = asyncio.get_running_loop()
            deadline = loop.time() + wait_s
            while not grant.files and not uploads.expired(grant) and loop.time() < deadline:
                await asyncio.sleep(min(POLL_INTERVAL_S, max(deadline - loop.time(), 0)))

            files = []
            for doc_id in grant.files:
                stored = pandoc.store.get(doc_id)
                if stored:
                    files.append({"id": stored.id, "filename": stored.filename,
                                  "size": stored.size, "url": stored.url})
            expired = uploads.expired(grant)
            if files:
                lines = [f"{len(files)} file(s) uploaded:",
                         *(f"- {f['filename']} ({f['size']} bytes), id {f['id']}" for f in files)]
            else:
                lines = ["No files uploaded yet."]
            lines.append("The link has expired." if expired
                         else f"The link accepts {grant.remaining} more file(s).")
            call.result = ToolResult(
                content="\n".join(lines),
                structured_content=UploadStatusReply(
                    files=files, remaining=0 if expired else grant.remaining, expired=expired,
                ).structured(),
            )
        return finish(call, "check_upload")
