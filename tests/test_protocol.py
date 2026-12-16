"""
Protocol tests: both discovery modes over memory, Streamable HTTP and stdio (R3-R8)

Each test pins its mode; see tests/protocol.py.
"""

import base64
import io
import json
import logging
import re
import zipfile

import pytest
from fastmcp import Client
from mcp_service_kit import BaseServerConfig

from pandoc_mcp.server import INSTRUCTIONS

from .conftest import requires_pandoc
from .protocol import (
    BASE_URL,
    DISCOVERY_MODES,
    DISCOVERY_TOOLS,
    MARKDOWN,
    PANDOC_TOOLS,
    TRANSPORTS,
    call,
    connect,
    docx_text,
    make_server,
    protocol,
)

pytestmark = protocol


# ------------------------------------------------------------------ R3, R4 · catalog and text

@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
@pytest.mark.parametrize("transport", TRANSPORTS)
async def test_lists_tools_and_instructions(app_config, transport, mode):
    async with connect(app_config, transport, mode) as conn:
        names = {t.name for t in await conn.client.list_tools()}
        instructions = conn.client.instructions
        if mode == "dynamic":
            full = await conn.client.call_tool_mcp("get_instructions", {})
    if mode == "eager":
        assert names == PANDOC_TOOLS
        assert instructions == INSTRUCTIONS
    else:
        assert names == DISCOVERY_TOOLS
        assert "get_instructions" in instructions and "shared secrets" in instructions
        assert full.content[0].text == INSTRUCTIONS


def test_default_mode_is_dynamic(monkeypatch):
    for name in ("MCP_TOOL_DISCOVERY", "MCP_TOOL_SEARCH_MAX_RESULTS"):
        monkeypatch.delenv(name, raising=False)
    assert BaseServerConfig().tool_discovery == "dynamic"


@requires_pandoc
async def test_stdio_without_flag_uses_dynamic(app_config):
    async with connect(app_config, "stdio", None) as conn:
        names = {t.name for t in await conn.client.list_tools()}
    assert names == DISCOVERY_TOOLS


@requires_pandoc
async def test_eager_from_environment_only(app_config):
    """MCP_TOOL_DISCOVERY=eager with no CLI flag reaches the server (Rollout step 3)"""
    async with connect(app_config, "stdio", None, env={"MCP_TOOL_DISCOVERY": "eager"}) as conn:
        names = {t.name for t in await conn.client.list_tools()}
    assert names == PANDOC_TOOLS


# ------------------------------------------------------------------ R5 · proxied equals direct

DOC_ID = re.compile(r"\b[0-9a-f]{32}\b")
UPLOAD_TOKEN = re.compile(r"/upload/[A-Za-z0-9_-]+")
BYTE_COUNT = re.compile(r"\(\d+ bytes\)")


def normalized(result) -> dict:
    """The result with per-call values replaced: ids, upload tokens, and a docx by its
    word/document.xml. The zip carries creation times, so its byte count can differ between
    two calls a second apart; the count is replaced too."""
    dumped = result.model_dump(mode="json", by_alias=True, exclude_none=True)
    for block in dumped["content"]:
        resource = block.get("resource", {})
        if "blob" in resource:
            resource["blob"] = docx_text(base64.b64decode(resource["blob"]))
            dumped["structuredContent"]["size"] = "<size>"
            summary = dumped["content"][0]
            summary["text"] = BYTE_COUNT.sub("(<size> bytes)", summary["text"])
    text = UPLOAD_TOKEN.sub("/upload/<token>", DOC_ID.sub("<id>", json.dumps(dumped)))
    return {key: value for key, value in json.loads(text).items()
            if key in ("content", "structuredContent", "isError")}


async def both_ways(client, name, args):
    direct = await client.call_tool_mcp(name, args)
    proxied = await call(client, "dynamic", name, args)
    return direct, proxied


PARITY_CASES = {
    "html text": ("convert_document", {"contents": MARKDOWN, "output_format": "html"}),
    "docx resource": ("convert_document", {"contents": MARKDOWN, "output_format": "docx"}),
    "inline false": ("convert_document",
                     {"contents": MARKDOWN, "output_format": "odt", "inline": False}),
    "list_assets": ("list_assets", {}),
    "bad format": ("convert_document", {"contents": "x", "output_format": "nonsense"}),
    "unknown document": ("get_document", {"document": "0" * 32}),
    "unknown upload": ("check_upload", {"upload_id": "nope"}),
    "upload link": ("create_upload_link", {"max_files": 2}),
}
FAILING = {"bad format", "unknown document", "unknown upload"}


@requires_pandoc
@pytest.mark.parametrize("transport", TRANSPORTS)
@pytest.mark.parametrize("case", PARITY_CASES)
async def test_proxied_equals_direct(app_config, transport, case):
    name, args = PARITY_CASES[case]
    async with connect(app_config, transport, "dynamic") as conn:
        direct, proxied = await both_ways(conn.client, name, args)
    # upload links need the HTTP server: on memory and stdio the tool refuses
    failing = case in FAILING or (case == "upload link" and transport != "http")
    assert direct.is_error is failing
    assert normalized(proxied) == normalized(direct)


@requires_pandoc
@pytest.mark.parametrize("transport", TRANSPORTS)
async def test_proxied_equals_direct_get_document(app_config, transport):
    async with connect(app_config, transport, "dynamic") as conn:
        made = await conn.client.call_tool_mcp("convert_document", {
            "contents": MARKDOWN, "output_format": "docx"})
        args = {"document": made.structured_content["id"]}
        direct, proxied = await both_ways(conn.client, "get_document", args)
    assert direct.is_error is False
    assert normalized(proxied) == normalized(direct)


@requires_pandoc
async def test_proxied_equals_direct_check_upload(app_config):
    async with connect(app_config, "http", "dynamic") as conn:
        link = await conn.client.call_tool_mcp("create_upload_link", {"max_files": 2})
        url = link.structured_content["upload_url"].removeprefix(BASE_URL)
        assert (await conn.http.post(url, files={"file": ("a.md", b"# Hi")})).status_code == 200
        args = {"upload_id": link.structured_content["upload_id"]}
        direct, proxied = await both_ways(conn.client, "check_upload", args)
    assert direct.is_error is False and direct.structured_content["files"]
    assert proxied.model_dump() == direct.model_dump()


# ------------------------------------------------------------------ R6 · exact-name search

@requires_pandoc
@pytest.mark.parametrize("transport", ["memory", "http"])
async def test_exact_name_search(app_config, transport):
    app_config.server.tool_search_max_results = 1
    async with connect(app_config, transport, "dynamic") as conn:
        for name in sorted(PANDOC_TOOLS):
            found = await conn.client.call_tool_mcp("search_tools", {"query": name})
            assert found.is_error is False, name
            assert [t["name"] for t in found.structured_content["result"]] == [name]


# ------------------------------------------------------------------ R7 · authentication

def rpc(method: str, params: dict) -> dict:
    return {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}


MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


@pytest.mark.parametrize("token", [None, ""], ids=["unset", "empty"])
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
async def test_http_without_token_refuses_to_start(app_config, mode, token):
    """An unset or empty PANDOC_MCP_TOKEN (.env.example ships it empty) stops HTTP startup"""
    app_config.server.tool_discovery = mode
    server = make_server(app_config, mode="http", auth=True, token=token)
    with pytest.raises(ValueError, match="PANDOC_MCP_TOKEN must be set"):
        server.create_asgi_app()


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
async def test_http_rejects_missing_and_wrong_tokens(app_config, mode):
    async with connect(app_config, "http", mode) as conn:
        requests = [rpc("tools/list", {}),
                    rpc("tools/call", {"name": "search_tools", "arguments": {"query": "convert"}})]
        for headers in ({}, {"Authorization": "Bearer wrong"}):
            for body in requests:
                response = await conn.http.post("/mcp", json=body,
                                                headers={**MCP_HEADERS, **headers})
                assert response.status_code == 401, (headers, body["method"])
            for method in ("GET", "DELETE"):  # the SSE stream and session close
                response = await conn.http.request(method, "/mcp",
                                                   headers={**MCP_HEADERS, **headers})
                assert response.status_code == 401, (headers, method)
        # the client connected with the right token works
        assert await conn.client.list_tools()
        if mode == "dynamic":
            found = await conn.client.call_tool_mcp("search_tools", {"query": "convert_document"})
            assert found.is_error is False


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
async def test_no_auth_serves_without_token_and_warns(app_config, mode, caplog):
    with caplog.at_level(logging.WARNING):
        async with connect(app_config, "http", mode, token=None, auth=False) as conn:
            names = {t.name for t in await conn.client.list_tools()}
    assert names == (PANDOC_TOOLS if mode == "eager" else DISCOVERY_TOOLS)
    assert "Authentication is disabled" in caplog.text


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
async def test_stdio_needs_no_token(app_config, mode):
    async with connect(app_config, "stdio", mode, token=None) as conn:
        result = await call(conn.client, mode, "list_assets", {})
    assert result.is_error is False


# ------------------------------------------------------------------ R8 · both transports

async def conversions(client, mode):
    html = await call(client, mode, "convert_document", {
        "contents": MARKDOWN, "output_format": "html", "standalone": False})
    docx = await call(client, mode, "convert_document", {
        "contents": MARKDOWN, "output_format": "docx"})
    return normalized(html), normalized(docx)


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
@pytest.mark.parametrize("transport", ["http", "stdio"])
async def test_conversions_match_in_memory(app_config, transport, mode):
    """A text and a binary conversion give the in-memory result on each transport. The
    in-memory client runs on a server with the same config: the HTTP server's own app over
    HTTP; a stdio-config server for stdio, whose subprocess has that config."""
    async with connect(app_config, transport, mode) as conn:
        html, docx = await conversions(conn.client, mode)
        if conn.server is not None:
            async with Client(conn.server._mcp_app) as memory:
                expected = await conversions(memory, mode)
    if transport == "stdio":
        async with connect(app_config, "memory", mode) as memory:
            expected = await conversions(memory.client, mode)
    assert (html, docx) == expected
    assert html["isError"] is False and docx["isError"] is False
    assert "<em>emphasis</em>" in html["content"][1]["text"]
    assert "emphasis" in docx["content"][1]["resource"]["blob"]  # word/document.xml
    assert docx["content"][1]["resource"]["mimeType"].endswith("wordprocessingml.document")


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
async def test_http_server_runs_pandoc_sandboxed(app_config, mode):
    """Over HTTP a referenced server file is not embedded: the sandbox is on end to end"""
    async with connect(app_config, "http", mode) as conn:
        result = await call(conn.client, mode, "convert_document", {
            "contents": "![x](/etc/hostname)\n", "output_format": "docx"})
    assert result.is_error is False
    assert any("hostname" in w for w in result.structured_content["warnings"])
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(result.content[1].resource.blob))) as z:
        assert not any(n.startswith("word/media/") for n in z.namelist())


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
async def test_upload_flow_and_download_over_http(app_config, mode):
    async with connect(app_config, "http", mode) as conn:
        link = await call(conn.client, mode, "create_upload_link", {"max_files": 1})
        assert link.is_error is False
        url = link.structured_content["upload_url"].removeprefix(BASE_URL)
        uploaded = await conn.http.post(url, files={"file": ("notes.md", MARKDOWN.encode())})
        assert uploaded.status_code == 200
        checked = await call(conn.client, mode, "check_upload", {
            "upload_id": link.structured_content["upload_id"], "wait_s": 5})
        [stored] = checked.structured_content["files"]
        assert stored["filename"] == "notes.md"
        converted = await call(conn.client, mode, "convert_document", {
            "document": stored["id"], "output_format": "html", "inline": False})
        download = await conn.http.get(
            converted.structured_content["url"].removeprefix(BASE_URL))
    assert download.status_code == 200 and "<em>emphasis</em>" in download.text


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
async def test_upload_link_refused_on_stdio(app_config, mode):
    async with connect(app_config, "stdio", mode) as conn:
        result = await call(conn.client, mode, "create_upload_link", {})
    assert result.is_error is True and "input_path instead" in result.content[0].text
