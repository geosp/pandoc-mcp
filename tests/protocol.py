"""
Test helpers shared by the suite: servers, clients per transport and discovery mode, and calls

- memory: fastmcp's in-process transport on the server's FastMCP app
- http: Streamable HTTP to the server's ASGI app in-process, with the bearer token and no socket
- stdio: the real `python -m pandoc_mcp.server --mode stdio` in a subprocess

Ordinary tests take their discovery mode from the suite's --tool-discovery option (through the
app_config fixture) and call tools through open_client(), which goes the way a client in that mode
does. Protocol tests pin their mode themselves; they are marked `protocol` and run only in the
default `dynamic` pass.
"""

import base64
import contextlib
import io
import os
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

import httpx2
import pytest
from fastmcp import Client, FastMCP
from fastmcp.client.transports import StdioTransport, StreamableHttpTransport
from mcp.types import CallToolResult
from pydantic import SecretStr

from pandoc_mcp.server import PandocMCPServer
from pandoc_mcp.service import PandocMCPService

TRANSPORTS = ("memory", "http", "stdio")
DISCOVERY_MODES = ("dynamic", "eager")
PANDOC_TOOLS = {"convert_document", "get_document", "list_assets", "create_upload_link",
                "check_upload"}
DISCOVERY_TOOLS = {"search_tools", "call_tool", "get_instructions"}
TOKEN = "secret"
BASE_URL = "http://pandoc.test:8301"
CLIENT_TIMEOUTS = {"timeout": 120, "init_timeout": 60}
MARKDOWN = "# Title\n\nSome *emphasis* and a list:\n\n- one\n- two\n"

protocol = pytest.mark.protocol


def blob(result) -> bytes:
    """The embedded file of a convert/get result"""
    return base64.b64decode(result.content[1].resource.blob)


def docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return z.read("word/document.xml").decode()


def make_server(app_config, mode="stdio", auth=True, token=None):
    """A server on app_config; token None means unset, "" means set but empty"""
    app_config.server.transport = mode
    app_config.server.auth_enabled = auth
    app_config.pandoc.token = SecretStr(token) if token is not None else None
    return PandocMCPServer(app_config.server, PandocMCPService(app_config))


async def call(client: Client, mode: str, name: str, args: dict) -> CallToolResult:
    """Call a pandoc tool the way a client in `mode` would: proxied in dynamic, direct in eager"""
    if mode == "dynamic":
        return await client.call_tool_mcp("call_tool", {"name": name, "arguments": args})
    return await client.call_tool_mcp(name, args)


async def contracts(client: Client, mode: str) -> dict[str, dict]:
    """Each pandoc tool's outputSchema, fetched the way a client in `mode` does: from
    tools/list in eager mode, from an exact-name search_tools in dynamic mode"""
    if mode == "eager":
        return {t.name: t.output_schema for t in await client.list_tools()
                if t.name in PANDOC_TOOLS}
    found = {}
    for name in sorted(PANDOC_TOOLS):
        result = await client.call_tool_mcp("search_tools", {"query": name})
        entry = next(e for e in result.structured_content["result"] if e["name"] == name)
        found[name] = entry["outputSchema"]
    return found


class ModeClient:
    """A fastmcp Client whose call_tool goes the way a client in `mode` calls: through
    call_tool in dynamic mode, directly in eager mode. It uses fastmcp's own Client.call_tool,
    so a failed call raises fastmcp's ToolError."""

    def __init__(self, client: Client, mode: str):
        self.client, self.mode = client, mode

    async def __aenter__(self) -> "ModeClient":
        await self.client.__aenter__()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.client.__aexit__(*exc)

    async def call_tool(self, name: str, args: dict):
        if self.mode == "dynamic":
            return await self.client.call_tool("call_tool", {"name": name, "arguments": args})
        return await self.client.call_tool(name, args)


def open_client(server: PandocMCPServer, app: FastMCP | None = None) -> ModeClient:
    """An in-memory client on `app` (default: a new app of `server`), in the server's mode"""
    target = app if app is not None else server.create_mcp_app()
    return ModeClient(Client(target), server.config.tool_discovery)


@dataclass
class Connection:
    client: Client
    server: PandocMCPServer | None  # None over stdio: the server runs in another process
    http: httpx2.AsyncClient | None  # plain HTTP to the same app, for upload and download routes


def stdio_env(app_config, extra: dict[str, str] | None = None) -> dict[str, str]:
    """The stdio server's environment: the parent's without MCP_* or PANDOC_MCP_*, plus the
    test's dirs and `extra`. The kit's main() calls load_dotenv(), which would find the repo's
    .env from the kit's place in .venv, so dotenv loading is turned off."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("MCP_", "PANDOC_MCP_"))}
    env["PYTHON_DOTENV_DISABLED"] = "1"
    env["PANDOC_MCP_OUTPUT_DIR"] = str(app_config.pandoc.output_dir)
    env["PANDOC_MCP_ASSETS_DIR"] = str(Path(app_config.pandoc.assets_dir).resolve())
    env["PANDOC_MCP_PUBLIC_BASE_URL"] = app_config.pandoc.public_base_url
    if "PANDOC_MCP_PUPPETEER_CONFIG" in os.environ:  # the image's Chromium settings for mmdc
        env["PANDOC_MCP_PUPPETEER_CONFIG"] = os.environ["PANDOC_MCP_PUPPETEER_CONFIG"]
    return {**env, **(extra or {})}


@contextlib.asynccontextmanager
async def connect(app_config, transport: str, mode: str | None, *, token: str | None = TOKEN,
                  auth: bool = True, env: dict[str, str] | None = None):
    """A connected client on `transport` with discovery `mode` pinned. Over HTTP the server
    requires TOKEN unless `auth` is False; the client sends `token`. Over stdio, mode None
    passes no --tool-discovery flag, so the server uses its default or `env`'s setting."""
    if mode is not None:
        app_config.server.tool_discovery = mode
    async with contextlib.AsyncExitStack() as stack:
        server, http = None, None
        if transport == "memory":
            server = make_server(app_config)
            server.service.initialize()
            target = server.create_mcp_app()
        elif transport == "http":
            server = make_server(app_config, mode="http", auth=auth, token=TOKEN if auth else None)
            app = server.create_asgi_app()
            await stack.enter_async_context(app.router.lifespan_context(app))

            def asgi_client(**kwargs):
                return httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), **kwargs)

            target = StreamableHttpTransport(
                f"{BASE_URL}/mcp", auth=token, httpx_client_factory=asgi_client)
            http = await stack.enter_async_context(asgi_client(base_url=BASE_URL))
        elif transport == "stdio":
            flags = ["--tool-discovery", mode] if mode is not None else []
            target = StdioTransport(
                sys.executable, ["-m", "pandoc_mcp.server", "--mode", "stdio", *flags],
                env=stdio_env(app_config, env), keep_alive=False)
        else:
            raise ValueError(f"unknown transport {transport!r}")
        client = await stack.enter_async_context(Client(target, **CLIENT_TIMEOUTS))
        yield Connection(client, server, http)
