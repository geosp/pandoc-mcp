"""
Protocol test helpers: one MCP client per transport and discovery mode

- memory: fastmcp's in-process transport on the server's FastMCP app
- http: Streamable HTTP to the server's ASGI app in-process, with the bearer token and no socket
- stdio: the real `python -m pandoc_mcp.server --mode stdio` in a subprocess

Protocol tests pin their discovery mode themselves, so the suite's --tool-discovery option does
not change them; they are marked `protocol` and run only in the default `dynamic` pass.
"""

import contextlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import httpx2
import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport, StreamableHttpTransport
from mcp.types import CallToolResult
from pydantic import SecretStr

from pandoc_mcp.server import PandocMCPServer
from pandoc_mcp.service import PandocMCPService

TRANSPORTS = ("memory", "http", "stdio")
TOKEN = "secret"
BASE_URL = "http://pandoc.test:8301"
CLIENT_TIMEOUTS = {"timeout": 120, "init_timeout": 60}

protocol = pytest.mark.protocol


def make_server(app_config, mode="stdio", auth=True, token=None):
    app_config.server.transport = mode
    app_config.server.auth_enabled = auth
    app_config.pandoc.token = SecretStr(token) if token else None
    return PandocMCPServer(app_config.server, PandocMCPService(app_config))


@dataclass
class Connection:
    client: Client
    server: PandocMCPServer | None  # None over stdio: the server runs in another process
    http: httpx2.AsyncClient | None  # plain HTTP to the same app, for upload and download routes


def stdio_env(app_config) -> dict[str, str]:
    """The parent's environment without MCP_* or PANDOC_MCP_*, plus the test's dirs"""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("MCP_", "PANDOC_MCP_"))}
    env["PANDOC_MCP_OUTPUT_DIR"] = str(app_config.pandoc.output_dir)
    env["PANDOC_MCP_ASSETS_DIR"] = str(Path(app_config.pandoc.assets_dir).resolve())
    return env


@contextlib.asynccontextmanager
async def connect(app_config, transport: str, mode: str, *, token: str | None = TOKEN,
                  auth: bool = True):
    """A connected client on `transport` with discovery `mode` pinned. Over HTTP the server
    requires TOKEN unless `auth` is False; the client sends `token`."""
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
            target = StdioTransport(
                sys.executable,
                ["-m", "pandoc_mcp.server", "--mode", "stdio", "--tool-discovery", mode],
                env=stdio_env(app_config),
                keep_alive=False,
            )
        else:
            raise ValueError(f"unknown transport {transport!r}")
        client = await stack.enter_async_context(Client(target, **CLIENT_TIMEOUTS))
        yield Connection(client, server, http)


async def call(client: Client, mode: str, name: str, args: dict) -> CallToolResult:
    """Call a pandoc tool the way a client in `mode` would: proxied in dynamic, direct in eager"""
    if mode == "dynamic":
        return await client.call_tool_mcp("call_tool", {"name": name, "arguments": args})
    return await client.call_tool_mcp(name, args)
