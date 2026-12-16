"""
A program that drives pandoc-mcp through its typed contracts, with no LLM

It reads only the JSON parts of the contract: tool names, `outputSchema`, `isError`,
`structuredContent` and its error codes. Display text (`content[0]`) is never read; the document
block (`content[1]`) is read only as data, when `inline_content` says it is there. The recipe is
mcp-service-kit's (docs/CONTRACT.md): find a tool by exact name, call it directly (eager mode) or
through `call_tool` (dynamic mode), validate the result against the advertised schema, and
branch on `isError` and `error.code`.

    # stdio: starts `python -m pandoc_mcp.server --mode stdio`
    uv run python examples/contract_client.py
    uv run python examples/contract_client.py --stdio-command "docker run -i --rm pandoc-mcp \\
        pandoc-mcp --mode stdio"

    # Streamable HTTP; the bearer token comes from PANDOC_MCP_TOKEN
    PANDOC_MCP_TOKEN=... uv run python examples/contract_client.py --url http://localhost:8301/mcp

It prints the name of each check, never a URL: download and upload URLs are credentials.
To embed it, pass your own connected Client to run_scenario().
"""

import argparse
import asyncio
import base64
import io
import os
import shlex
import sys
import zipfile
from typing import Any

import httpx2
import jsonschema
from fastmcp import Client
from fastmcp.client.transports import StdioTransport, StreamableHttpTransport

SEARCH_TOOL_NAME = "search_tools"
CALL_TOOL_NAME = "call_tool"
DEFAULT_STDIO_COMMAND = f"{shlex.quote(sys.executable)} -m pandoc_mcp.server --mode stdio"
MARKDOWN = "# Report\n\nSome *emphasis* and a list:\n\n- one\n- two\n"


class ContractError(RuntimeError):
    """A call came back as an error result, or an answer broke the expected shape.
    `code` is `structuredContent.error.code`, or None for FastMCP's text-only failures."""

    def __init__(self, message: str, code: str | None = None,
                 details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.details = details


class Tools:
    """One server's tools: how they are discovered, called and validated"""

    def __init__(self, client: Client):
        self.client = client
        self.dynamic: bool | None = None
        self.schemas: dict[str, dict[str, Any] | None] = {}

    async def schema(self, name: str) -> dict[str, Any] | None:
        """The tool's advertised outputSchema: from tools/list in eager mode, from an
        exact-name search_tools in dynamic mode (the kit ranks an exact name first)"""
        if name in self.schemas:
            return self.schemas[name]
        listed = {tool.name: tool for tool in await self.client.list_tools()}
        self.dynamic = SEARCH_TOOL_NAME in listed
        if not self.dynamic:
            if name not in listed:
                raise LookupError(f"tools/list has no tool named {name!r}")
            self.schemas[name] = listed[name].output_schema
            return self.schemas[name]
        found = await self.client.call_tool_mcp(SEARCH_TOOL_NAME, {"query": name})
        if found.is_error:
            raise_error(f"search_tools failed for {name!r}", found)
        entries = (found.structured_content or {}).get("result") or []
        entry = next((e for e in entries if isinstance(e, dict) and e.get("name") == name), None)
        if entry is None:
            raise LookupError(f"search found no tool named {name!r}")
        self.schemas[name] = entry.get("outputSchema")
        return self.schemas[name]

    async def call(self, name: str, arguments: dict[str, Any]) -> Any:
        """Call a tool the way this server's mode expects; return the raw result"""
        schema = await self.schema(name)
        if schema is None:  # e.g. a pandoc-mcp before 0.2.0: there is no contract to check
            raise ContractError(f"tool {name!r} advertises no outputSchema")
        if self.dynamic:
            result = await self.client.call_tool_mcp(
                CALL_TOOL_NAME, {"name": name, "arguments": arguments})
        else:
            result = await self.client.call_tool_mcp(name, arguments)
        if not result.is_error:
            jsonschema.validate(result.structured_content, schema)
        return result

    async def run(self, name: str, arguments: dict[str, Any]) -> Any:
        """A call that must succeed: its validated result"""
        result = await self.call(name, arguments)
        if result.is_error:
            raise_error(f"tool {name!r} failed", result)
        return result

    async def fails(self, name: str, arguments: dict[str, Any], code: str) -> None:
        """A call that must fail with `code`"""
        result = await self.call(name, arguments)
        if not result.is_error:
            raise ContractError(f"tool {name!r} succeeded; expected {code}")
        error = (result.structured_content or {}).get("error") or {}
        if error.get("code") != code:
            raise ContractError(f"tool {name!r} failed with {error.get('code')}; expected "
                                f"{code}", error.get("code"), error.get("details"))


def raise_error(prefix: str, result: Any) -> None:
    error = (result.structured_content or {}).get("error")
    code = error.get("code") if isinstance(error, dict) else None
    details = error.get("details") if isinstance(error, dict) else None
    raise ContractError(f"{prefix}: code={code}", code, details)


def check(condition: bool, what: str) -> None:
    if not condition:
        raise ContractError(f"check failed: {what}")


def document_block(result: Any) -> Any:
    """The document in a convert/get result, by inline_content; None when not inline"""
    kind = result.structured_content["inline_content"]
    if kind == "none":
        return None
    block = result.content[1]
    check(block.type == kind, f"content[1] is the {kind} block")
    return block.text if kind == "text" else base64.b64decode(block.resource.blob)


async def run_scenario(client: Client, http: httpx2.AsyncClient | None = None) -> list[str]:
    """Drive every workflow. Over HTTP pass `http`, a plain client for the upload and
    download routes; without it the upload flow must refuse. Returns the checks passed."""
    tools, passed = Tools(client), []

    html = await tools.run("convert_document", {"contents": MARKDOWN, "output_format": "html",
                                                "standalone": False})
    check("<em>emphasis</em>" in document_block(html), "html text inline")
    passed.append("text conversion")

    docx = await tools.run("convert_document", {"contents": MARKDOWN, "output_format": "docx"})
    with zipfile.ZipFile(io.BytesIO(document_block(docx))) as z:
        check("emphasis" in z.read("word/document.xml").decode(), "docx embedded resource")
    passed.append("binary conversion")

    by_url = await tools.run("convert_document", {"document": docx.structured_content["id"],
                                                  "output_format": "odt", "inline": False})
    reply = by_url.structured_content
    check((reply["inline_content"], reply["not_inline_reason"]) == ("none", "not_requested"),
          "inline=false")
    check(document_block(by_url) is None and bool(reply["url"]), "inline=false has a url")
    if http is not None:
        download = await http.get(reply["url"])
        check(download.status_code == 200 and len(download.content) == reply["size"],
              "download by URL")
        passed.append("inline=false and download")
    else:
        passed.append("inline=false")

    fetched = await tools.run("get_document", {"document": docx.structured_content["id"]})
    check(fetched.structured_content["metadata"].get("output_format") == "docx", "metadata")
    passed.append("get_document")

    assets = await tools.run("list_assets", {})
    check(isinstance(assets.structured_content["filters"], list), "asset lists")
    passed.append("list_assets")

    await tools.fails("convert_document", {"output_format": "html"}, "invalid_arguments")
    await tools.fails("convert_document", {"contents": "x", "output_format": "nonsense"},
                      "unsupported_format")
    await tools.fails("get_document", {"document": "0" * 32}, "document_not_found")
    await tools.fails("check_upload", {"upload_id": "unknown"}, "unknown_upload")
    passed.append("error codes")

    if http is None:
        await tools.fails("create_upload_link", {}, "needs_http")
        passed.append("upload links refused without HTTP")
        return passed
    link = (await tools.run("create_upload_link", {"max_files": 1})).structured_content
    uploaded = await http.post(link["upload_url"],
                               files={"file": ("notes.md", MARKDOWN.encode())})
    check(uploaded.status_code == 200, "upload accepted")
    status = (await tools.run("check_upload", {"upload_id": link["upload_id"],
                                               "wait_s": 10})).structured_content
    check([f["filename"] for f in status["files"]] == ["notes.md"], "upload listed")
    converted = await tools.run("convert_document", {"document": status["files"][0]["id"],
                                                     "output_format": "gfm"})
    check("*emphasis*" in document_block(converted), "uploaded document converts")
    passed.append("upload flow")
    return passed


def _transport(url: str | None, stdio_command: str):
    if url is not None:
        return StreamableHttpTransport(url, auth=os.environ.get("PANDOC_MCP_TOKEN") or None)
    command, *args = shlex.split(stdio_command)
    return StdioTransport(command, args, env=dict(os.environ), keep_alive=False)


async def _amain(url: str | None, stdio_command: str) -> int:
    try:
        async with Client(_transport(url, stdio_command)) as client:
            if url is None:
                passed = await run_scenario(client)
            else:
                async with httpx2.AsyncClient(timeout=60) as http:
                    passed = await run_scenario(client, http)
    except ContractError as e:
        print(f"contract check failed: {e} (code={e.code})")
        return 1
    except LookupError as e:
        print(f"no such tool: {e}")
        return 1
    except jsonschema.ValidationError as e:
        # where and which rule only: the failing value could be a download URL
        where = "/".join(str(p) for p in e.absolute_path) or "(the whole reply)"
        print(f"a result breaks its advertised schema at {where} ({e.validator})")
        return 1
    for name in passed:
        print(f"ok: {name}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Drive pandoc-mcp's typed contracts, no LLM.")
    parser.add_argument("--url", help="Streamable HTTP endpoint, e.g. http://localhost:8301/mcp; "
                                      "the token comes from PANDOC_MCP_TOKEN")
    parser.add_argument("--stdio-command", default=DEFAULT_STDIO_COMMAND,
                        help="Command that starts a stdio server (default: %(default)s)")
    args = parser.parse_args()
    sys.exit(asyncio.run(_amain(args.url, args.stdio_command)))


if __name__ == "__main__":
    main()
