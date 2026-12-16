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

import jsonschema
import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError
from mcp_service_kit import BaseServerConfig

from pandoc_mcp.replies import ConvertReply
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
    contracts,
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


# ------------------------------------------------------------------ R9, R10 · typed contracts

def validate(result, schemas: dict, name: str) -> None:
    """A success's structured content against the tool's advertised schema, which is open to
    added keys: so every returned key must also be one the schema names (R9)"""
    assert result.is_error is False, result
    jsonschema.validate(result.structured_content, schemas[name])
    assert_named(result.structured_content, schemas[name])


def assert_named(value, schema: dict, where: str = "") -> None:
    """Every key in `value` is a property its schema names, at every depth"""
    for option in schema.get("anyOf", []):
        if option.get("type") == type_name(value):
            return assert_named(value, option, where)
    if isinstance(value, dict) and "properties" in schema:
        unnamed = set(value) - set(schema["properties"])
        assert not unnamed or schema.get("additionalProperties") is True, (where, unnamed)
        for key, item in value.items():
            if key in schema["properties"]:
                assert_named(item, schema["properties"][key], f"{where}.{key}")
    elif isinstance(value, list) and "items" in schema:
        for item in value:
            assert_named(item, schema["items"], f"{where}[]")


def type_name(value) -> str:
    return {dict: "object", list: "array", str: "string", bool: "boolean",
            type(None): "null"}.get(type(value), "number")


@requires_pandoc
@pytest.mark.parametrize("transport", TRANSPORTS)
async def test_contracts_match_across_modes(app_config, transport):
    """Each tool's outputSchema is an object, the same from tools/list and from search_tools"""
    by_mode = {}
    for mode in DISCOVERY_MODES:
        async with connect(app_config, transport, mode) as conn:
            by_mode[mode] = await contracts(conn.client, mode)
    assert by_mode["eager"] == by_mode["dynamic"]
    assert set(by_mode["eager"]) == PANDOC_TOOLS
    for name, schema in by_mode["eager"].items():
        assert schema["type"] == "object", name
        jsonschema.Draft202012Validator.check_schema(schema)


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
        schemas = await contracts(conn.client, "dynamic")
    # upload links need the HTTP server: on memory and stdio the tool refuses
    failing = case in FAILING or (case == "upload link" and transport != "http")
    assert direct.is_error is failing
    assert normalized(proxied) == normalized(direct)
    if not failing:
        validate(direct, schemas, name)
        validate(proxied, schemas, name)


@requires_pandoc
@pytest.mark.parametrize("transport", TRANSPORTS)
async def test_proxied_equals_direct_get_document(app_config, transport):
    async with connect(app_config, transport, "dynamic") as conn:
        made = await conn.client.call_tool_mcp("convert_document", {
            "contents": MARKDOWN, "output_format": "docx"})
        args = {"document": made.structured_content["id"]}
        direct, proxied = await both_ways(conn.client, "get_document", args)
        schemas = await contracts(conn.client, "dynamic")
    assert normalized(proxied) == normalized(direct)
    validate(direct, schemas, "get_document")
    validate(proxied, schemas, "get_document")


@requires_pandoc
async def test_proxied_equals_direct_check_upload(app_config):
    async with connect(app_config, "http", "dynamic") as conn:
        link = await conn.client.call_tool_mcp("create_upload_link", {"max_files": 2})
        url = link.structured_content["upload_url"].removeprefix(BASE_URL)
        assert (await conn.http.post(url, files={"file": ("a.md", b"# Hi")})).status_code == 200
        args = {"upload_id": link.structured_content["upload_id"]}
        direct, proxied = await both_ways(conn.client, "check_upload", args)
        schemas = await contracts(conn.client, "dynamic")
    assert direct.structured_content["files"]
    assert proxied.model_dump() == direct.model_dump()
    validate(direct, schemas, "check_upload")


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
    schemas = await contracts(client, mode)
    validate(html, schemas, "convert_document")
    validate(docx, schemas, "convert_document")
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
        schemas = await contracts(conn.client, mode)
        for name, result in (("create_upload_link", link), ("check_upload", checked),
                             ("convert_document", converted)):
            validate(result, schemas, name)
        download = await conn.http.get(
            converted.structured_content["url"].removeprefix(BASE_URL))
    assert download.status_code == 200 and "<em>emphasis</em>" in download.text


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
async def test_upload_link_refused_on_stdio(app_config, mode):
    async with connect(app_config, "stdio", mode) as conn:
        result = await call(conn.client, mode, "create_upload_link", {})
    assert result.is_error is True and "input_path instead" in result.content[0].text


# ------------------------------------------------------------------ R12, R13 · error codes

def _two_charts(server, tmp_path):
    store = server.service.pandoc.store
    return {"resources": [store.save(b"x", "c.png").id, store.save(b"x", "c.png").id]}


def _small_input(server, tmp_path):
    server.service.pandoc.config.max_input_bytes = 1024
    return {}


def _tiny_timeout(server, tmp_path):
    server.service.pandoc.runner.timeout_s = 0.01
    return {}


def _broken_store(server, tmp_path):
    def broken(document):
        raise OSError("/secret/path")
    server.service.pandoc.get_document = broken
    return {}


def _file_as_folder(server, tmp_path):
    (tmp_path / "file.txt").write_text("x")
    return {"output_path": str(tmp_path / "file.txt" / "out.html")}


# code: (transport, tool, arguments, setup returning extra arguments, part of the message)
ERROR_CASES = {
    "invalid_arguments": ("memory", "convert_document", {"output_format": "html"}, None,
                          "Pass exactly one of"),
    "unsupported_format": ("memory", "convert_document",
                           {"contents": "x", "output_format": "nonsense"}, None,
                           "cannot write 'nonsense'"),
    "input_too_large": ("memory", "convert_document",
                        {"contents": "x" * 2000, "output_format": "html"}, _small_input,
                        "larger than 1024 bytes"),
    "limit_exceeded": ("memory", "convert_document",
                       {"contents": "x", "output_format": "html", "resources": ["x"] * 21},
                       None, "At most 20 resources"),
    "document_not_found": ("memory", "get_document", {"document": "0" * 32}, None,
                           "No stored document"),
    "asset_not_found": ("memory", "convert_document",
                        {"contents": "x", "output_format": "html", "defaults": "missing"},
                        None, "No defaults asset named 'missing'"),
    "duplicate_resource": ("memory", "convert_document",
                           {"contents": "x", "output_format": "html"}, _two_charts,
                           "Two resources are named 'c.png'"),
    "local_paths_disabled": ("http", "convert_document",
                             {"input_path": "/x.md", "output_format": "html"}, None,
                             "input_path is not available"),
    "input_file_not_found": ("stdio", "convert_document",
                             {"input_path": "/nonexistent.md", "output_format": "html"}, None,
                             "Input file not found"),
    "local_path_error": ("stdio", "convert_document",
                         {"contents": "x", "output_format": "html"}, _file_as_folder,
                         "file.txt"),
    "needs_http": ("memory", "create_upload_link", {}, None, "Upload links need the HTTP"),
    "unknown_upload": ("http", "check_upload", {"upload_id": "nope"}, None,
                       "Unknown or expired upload_id 'nope'"),
    "conversion_failed": ("memory", "convert_document",
                          {"contents": "not json", "input_format": "json",
                           "output_format": "html"}, None, "Pandoc failed:"),
    "conversion_timeout": ("memory", "convert_document",
                           {"contents": MARKDOWN, "output_format": "docx"}, _tiny_timeout,
                           "did not finish"),
    "internal_error": ("memory", "get_document", {}, _broken_store,
                       "get_document failed (OSError)"),
}


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
@pytest.mark.parametrize("code", ERROR_CASES)
async def test_error_codes(app_config, tmp_path, code, mode):
    """Each code comes back as isError with its envelope, the same direct and proxied; a
    FastMCP client still raises ToolError with the message"""
    transport, tool, args, setup, message = ERROR_CASES[code]
    async with connect(app_config, transport, mode) as conn:
        args = {**args, **(setup(conn.server, tmp_path) if setup else {})}
        results = [await conn.client.call_tool_mcp(tool, args)]
        if mode == "dynamic":
            results.append(await call(conn.client, mode, tool, args))
        with pytest.raises(ToolError) as raised:
            await conn.client.call_tool(tool, args)
    for result in results:
        assert result.is_error is True
        error = result.structured_content["error"]
        assert error["code"] == code and message in error["message"]
        assert result.content[0].text == error["message"]
    assert normalized(results[-1]) == normalized(results[0])
    assert str(raised.value) == results[0].content[0].text


@requires_pandoc
@pytest.mark.parametrize("mode", DISCOVERY_MODES)
@pytest.mark.parametrize("transport", ["memory", "http"])
async def test_reply_breaking_its_schema(app_config, transport, mode, monkeypatch, caplog):
    """The kit turns a reply that breaks its schema into output_validation_failed, with the
    payload in details; the payload's URL reaches no log line (R9, R14)"""
    real = ConvertReply.structured

    def broken(self):
        return {**real(self), "size": "large"}

    monkeypatch.setattr(ConvertReply, "structured", broken)
    args = {"contents": MARKDOWN, "output_format": "html"}
    with caplog.at_level(logging.DEBUG):
        async with connect(app_config, transport, mode) as conn:
            result = await call(conn.client, mode, "convert_document", args)
            if mode == "dynamic":  # the same envelope either way (R12)
                direct = await conn.client.call_tool_mcp("convert_document", args)
                assert normalized(direct) == normalized(result)
    assert result.is_error is True
    error = result.structured_content["error"]
    assert error["code"] == "output_validation_failed"
    payload = error["details"]["structured_content"]
    assert payload["size"] == "large" and "/documents/" in payload["url"]
    server_lines = [r.getMessage() for r in caplog.records if r.name != "httpx"]
    assert not any("/documents/" in line for line in server_lines)
    # an id alone may be logged; with its filename it would make the download URL
    assert not any(payload["id"] in line and payload["filename"] in line for line in server_lines)
