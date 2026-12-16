import base64
import contextlib
import io
import json
import logging
import re
import struct
import subprocess
import zipfile
import zlib

import httpx
import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError
from mcp_service_kit import discovery

from pandoc_mcp.replies import output_schema
from pandoc_mcp.server import INSTRUCTIONS

from .conftest import requires_pandoc, requires_xelatex
from .protocol import (
    BASE_URL,
    DISCOVERY_TOOLS,
    MARKDOWN,
    PANDOC_TOOLS,
    TOKEN,
    blob,
    call,
    contracts,
    docx_text,
    make_server,
    open_client,
)

pytestmark = requires_pandoc

async def test_tools_and_instructions(server, tool_discovery):
    async with Client(server.create_mcp_app()) as client:
        names = {t.name for t in await client.list_tools()}
        if tool_discovery == "eager":
            assert names == PANDOC_TOOLS
            assert "contents_base64" in client.instructions
        else:
            assert names == DISCOVERY_TOOLS
            full = await client.call_tool("get_instructions", {})
            assert "contents_base64" in full.content[0].text


async def test_bootstrap_instructions(server, tool_discovery):
    """Dynamic mode keeps the workflow and safety rules in the initialize text (R4)"""
    async with Client(server.create_mcp_app()) as client:
        if tool_discovery == "eager":
            assert client.instructions == INSTRUCTIONS
            return
        text = client.instructions
        # built on the kit's own discovery steps, so a kit rewording carries through (D3)
        assert text.startswith(discovery.bootstrap_instructions(server.service_description, True))
        for phrase in ("get_instructions", "inline=false", "create_upload_link", "check_upload",
                       "never paths", "Never ask the user for the server's token",
                       "shared secrets"):
            assert phrase in text, phrase
        full = await client.call_tool("get_instructions", {})
        assert full.content[0].text == INSTRUCTIONS


async def test_calls_take_the_modes_path(server, tool_discovery):
    """These tests call tools the way a client in the suite's mode does: through call_tool in
    the dynamic pass, directly in the eager pass (D4)"""
    from fastmcp.server.middleware import Middleware

    seen = []

    class Spy(Middleware):
        async def on_call_tool(self, context, call_next):
            seen.append(context.message.name)
            return await call_next(context)

    app = server.create_mcp_app()
    app.add_middleware(Spy())
    async with open_client(server, app) as client:
        await client.call_tool("list_assets", {})
    assert seen[0] == ("call_tool" if tool_discovery == "dynamic" else "list_assets")


def test_bootstrap_without_detailed_instructions_omits_get_instructions(server, monkeypatch):
    """The bootstrap text names get_instructions only when there are instructions (D3)"""
    monkeypatch.setattr(type(server), "instructions", property(lambda self: ""))
    assert "get_instructions" not in server.bootstrap_instructions()


async def test_markdown_to_html_inline(server):
    async with open_client(server) as client:
        result = await client.call_tool("convert_document", {
            "contents": MARKDOWN, "output_format": "html", "standalone": False})
    summary, html = result.content
    assert f"{BASE_URL}/documents/" in summary.text
    assert "<em>emphasis</em>" in html.text and "<html" not in html.text
    assert result.structured_content["filename"] == "document.html"


async def test_docx_roundtrip_through_base64(server):
    """The LLM flow: get a docx back inline, send it back as base64, read it as markdown"""
    async with open_client(server) as client:
        made = await client.call_tool("convert_document", {
            "contents": MARKDOWN, "output_format": "docx", "filename": "notes.md",
            "reference_doc": "default", "metadata": {"title": "My Notes"}})
        resource = made.content[1].resource
        assert resource.mime_type.endswith("wordprocessingml.document")
        data = base64.b64decode(resource.blob)
        assert "emphasis" in docx_text(data) and "My Notes" in docx_text(data)
        assert made.structured_content["filename"] == "notes.docx"

        back = await client.call_tool("convert_document", {
            "contents_base64": base64.b64encode(data).decode(), "filename": "notes.docx",
            "output_format": "gfm"})
        assert "*emphasis*" in back.content[1].text and "- one" in back.content[1].text

        # chaining by id gives the same result without resending the bytes
        by_id = await client.call_tool("convert_document", {
            "document": made.structured_content["id"], "output_format": "gfm"})
        assert by_id.content[1].text == back.content[1].text


async def test_inline_false_and_get_document(server):
    async with open_client(server) as client:
        made = await client.call_tool("convert_document", {
            "contents": MARKDOWN, "output_format": "odt", "inline": False})
        assert len(made.content) == 1 and "Not returned inline" in made.content[0].text
        fetched = await client.call_tool("get_document", {"document": made.structured_content["url"]})
    assert fetched.structured_content["metadata"]["output_format"] == "odt"
    assert fetched.content[1].resource.mime_type == "application/vnd.oasis.opendocument.text"


async def test_filters_and_defaults(server):
    async with open_client(server) as client:
        assets = await client.call_tool("list_assets", {})
        assert "pagebreak.lua" in assets.content[0].text
        result = await client.call_tool("convert_document", {
            "contents": "one\n\n\\newpage\n\ntwo\n", "output_format": "html",
            "filters": ["pagebreak"], "defaults": "report-html"})
    html = result.content[1].text
    assert "page-break-after" in html and "<!DOCTYPE html>" in html


async def failure(server, args: dict, tool: str = "convert_document") -> dict:
    """The error envelope of a call that must fail, called the way the suite's mode calls;
    a FastMCP client raises ToolError with its message"""
    async with open_client(server) as client:
        result = await call(client.client, client.mode, tool, args)
        with pytest.raises(ToolError) as raised:
            await client.call_tool(tool, args)
    assert result.is_error is True
    error = result.structured_content["error"]
    assert str(raised.value) == error["message"] == result.content[0].text
    return error


@pytest.mark.parametrize("args, code, message", [
    ({"output_format": "html"}, "invalid_arguments", "exactly one of"),
    ({"contents": "x", "document": "y", "output_format": "html"}, "invalid_arguments",
     "exactly one of"),
    ({"contents": "x", "output_format": "nonsense"}, "unsupported_format",
     "cannot write 'nonsense'"),
    ({"contents": "x", "input_format": "pdf", "output_format": "html"}, "unsupported_format",
     "cannot read 'pdf'"),
    ({"contents_base64": "%%%", "filename": "a.docx", "output_format": "md"},
     "invalid_arguments", "not valid base64"),
    ({"contents_base64": "aGVsbG8=", "output_format": "html"}, "invalid_arguments",
     "Cannot tell the input format"),
    ({"contents": "x", "output_format": "html", "filters": ["../../bin/sh"]},
     "invalid_arguments", "not a path"),
    ({"contents": "x", "output_format": "html", "defaults": "/etc/passwd"},
     "invalid_arguments", "not a path"),
    ({"contents": "x", "output_format": "html", "template": "../x"}, "invalid_arguments",
     "not a path"),
    ({"contents": "x", "output_format": "html", "reference_doc": "default"},
     "invalid_arguments", "only applies"),
    ({"document": "0" * 32, "output_format": "html"}, "document_not_found",
     "No stored document"),
])
async def test_bad_requests_are_coded_errors(server, args, code, message):
    error = await failure(server, args)
    assert error["code"] == code and message in error["message"]


async def test_oversize_input(server):
    server.service.pandoc.config.max_input_bytes = 1024
    error = await failure(server, {"contents_base64": base64.b64encode(b"x" * 2000).decode(),
                                   "filename": "a.md", "output_format": "html"})
    assert error["code"] == "input_too_large" and "larger than 1024" in error["message"]
    assert error["details"] == {"limit_bytes": 1024}


async def test_local_paths_in_stdio(server, tmp_path):
    source = tmp_path / "in.md"
    source.write_text(MARKDOWN)
    target = tmp_path / "out" / "result.docx"
    async with open_client(server) as client:
        result = await client.call_tool("convert_document", {
            "input_path": str(source), "output_path": str(target), "output_format": "docx"})
    assert target.read_bytes()[:2] == b"PK" and str(target) in result.content[0].text


async def test_local_paths_refused_over_http(app_config, tmp_path):
    server = make_server(app_config, mode="http", auth=False)
    server.service.initialize()
    async with open_client(server) as client:
        with pytest.raises(ToolError, match="input_path is not available"):
            await client.call_tool("convert_document", {
                "input_path": str(tmp_path / "x.md"), "output_format": "html"})


@pytest.mark.parametrize("sandbox, embedded", [(False, True), (True, False)])
async def test_sandbox_keeps_server_files_out_of_outputs(server, sandbox, embedded):
    """Unsandboxed, docx output embeds a referenced local file; the sandbox (HTTP default) stops it"""
    server.service.pandoc.sandbox = sandbox
    async with open_client(server) as client:
        result = await client.call_tool("convert_document", {
            "contents": "![x](/etc/hostname)\n", "output_format": "docx"})
    assert result.is_error is False
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(result.content[1].resource.blob))) as z:
        assert any(n.startswith("word/media/") for n in z.namelist()) is embedded
    assert any("hostname" in w for w in result.structured_content["warnings"]) is sandbox


@requires_xelatex
async def test_markdown_to_pdf(server):
    async with open_client(server) as client:
        result = await client.call_tool("convert_document", {
            "contents": MARKDOWN, "output_format": "pdf", "defaults": "academic-pdf",
            "metadata": {"title": "Paper"}})
    assert base64.b64decode(result.content[1].resource.blob)[:4] == b"%PDF"


def png_bytes() -> bytes:
    """A 2x2 red PNG, built without image libraries"""
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    raw = b"".join(b"\x00" + b"\xff\x00\x00" * 2 for _ in range(2))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


@contextlib.asynccontextmanager
async def http_server(app_config, **config):
    """An HTTP-mode server with an MCP client and a plain HTTP client on its ASGI app"""
    for key, value in config.items():
        setattr(app_config.pandoc, key, value)
    server = make_server(app_config, mode="http", token=TOKEN)
    app = server.create_asgi_app()
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=BASE_URL
    ) as http:
        yield server, open_client(server, server._mcp_app), http


async def test_http_requires_token(app_config):
    async with http_server(app_config) as (_, _, http):
        assert (await http.post("/mcp", json={})).status_code == 401
        # the old master-token upload route is gone
        response = await http.post("/upload", files={"file": ("a.md", b"# Hi")},
                                   headers={"Authorization": f"Bearer {TOKEN}"})
        assert response.status_code == 404


async def test_upload_link_flow(app_config):
    async with http_server(app_config) as (server, client, http):
        async with client:
            link = (await client.call_tool("create_upload_link", {"max_files": 2}))
            url, upload_id = link.structured_content["upload_url"], link.structured_content["upload_id"]
            assert url.startswith(f"{BASE_URL}/upload/") and upload_id not in url

            empty = await client.call_tool("check_upload", {"upload_id": upload_id})
            assert empty.structured_content == {"files": [], "remaining": 2, "expired": False}

            assert (await http.get(url)).status_code == 200
            uploaded = await http.post(url, files=[("file", ("../notes.md", MARKDOWN.encode())),
                                                   ("file", ("chart.png", png_bytes()))])
            assert uploaded.status_code == 200
            assert uploaded.json()["remaining"] == 0
            assert "id" not in uploaded.json()["files"][0]

            # used up: the link no longer works, even for its form
            assert (await http.post(url, files={"file": ("x.md", b"x")})).status_code == 404
            assert (await http.get(url)).status_code == 404

            checked = await client.call_tool("check_upload", {"upload_id": upload_id})
            files = {f["filename"]: f for f in checked.structured_content["files"]}
            assert set(files) == {"notes.md", "chart.png"}

            converted = await client.call_tool("convert_document", {
                "contents": "# Report\n\n![Chart](chart.png)\n", "output_format": "docx",
                "resources": [files["chart.png"]["id"]]})
            with zipfile.ZipFile(io.BytesIO(blob(converted))) as z:
                assert any(n.startswith("word/media/") for n in z.namelist())

            download = await http.get(files["notes.md"]["url"].removeprefix(BASE_URL))
            assert download.text == MARKDOWN


async def test_upload_link_expires_and_limits(app_config):
    async with http_server(app_config, upload_link_max_files=3) as (server, client, http):
        async with client:
            over = await call(client.client, client.mode, "create_upload_link", {"max_files": 4})
            assert over.structured_content == {"error": {
                "code": "limit_exceeded", "message": "max_files can be at most 3",
                "details": {"limit": 3}}}
            with pytest.raises(ToolError, match="at most 3"):
                await client.call_tool("create_upload_link", {"max_files": 4})
            link = await client.call_tool("create_upload_link", {"max_files": 1})
            url = link.structured_content["upload_url"]
            too_many = await http.post(url, files=[("file", ("a.md", b"a")), ("file", ("b.md", b"b"))])
            assert too_many.status_code == 400
            assert (await http.post(url + "x", files={"file": ("a.md", b"a")})).status_code == 404

            server.service.pandoc.uploads.clock = lambda: float("inf")
            assert (await http.post(url, files={"file": ("a.md", b"a")})).status_code == 404


async def test_upload_link_needs_http(server):
    async with open_client(server) as client:
        with pytest.raises(ToolError, match="input_path instead"):
            await client.call_tool("create_upload_link", {})


@pytest.mark.parametrize("sandbox", [False, True])
@pytest.mark.parametrize("output_format, embedded", [
    ("html", "data:image/png;base64,"),
    ("docx", "word/media/"),
])
async def test_resources_embed_images(server, sandbox, output_format, embedded):
    server.service.pandoc.sandbox = sandbox
    image = server.service.pandoc.store.save(png_bytes(), "chart.png")
    async with open_client(server) as client:
        result = await client.call_tool("convert_document", {
            "contents": "![Chart](./chart.png)\n", "output_format": output_format,
            "resources": [image.url]})
    if output_format == "html":
        assert embedded in result.content[1].text
    else:
        with zipfile.ZipFile(io.BytesIO(blob(result))) as z:
            assert any(n.startswith(embedded) for n in z.namelist())
    assert result.structured_content["warnings"] == []


async def test_resources_reject_duplicates(server):
    store = server.service.pandoc.store
    first, second = store.save(png_bytes(), "chart.png"), store.save(png_bytes(), "chart.png")
    async with open_client(server) as client:
        with pytest.raises(ToolError, match="Two resources are named 'chart.png'"):
            await client.call_tool("convert_document", {
                "contents": "x", "output_format": "html", "resources": [first.id, second.id]})


# Security limits #2 keeps; with the oversize, path and bad-request tests above, they run in
# both passes through open_client (R8)

@requires_xelatex
async def test_tex_cannot_read_server_files(server):
    error = await failure(server, {"contents": "Text.\n\n\\input{/etc/passwd}\n",
                                   "output_format": "pdf"})
    assert error["code"] == "conversion_failed"
    assert "outside its own directory" in error["details"]["hint"]
    assert error["message"].endswith(error["details"]["hint"])


async def test_timeout_is_enforced(server):
    server.service.pandoc.runner.timeout_s = 0.01
    error = await failure(server, {"contents": MARKDOWN, "output_format": "docx"})
    assert error["code"] == "conversion_timeout" and "did not finish" in error["message"]


# Inline availability (R11, D6)

@pytest.mark.parametrize("output_format, limits, inline, expected", [
    ("html", {}, True, ("text", None)),
    ("docx", {}, True, ("resource", None)),
    ("epub", {}, True, ("resource", None)),
    ("rtf", {}, True, ("text", None)),
    ("docx", {}, False, ("none", "not_requested")),
    ("html", {}, False, ("none", "not_requested")),
    ("docx", {"max_inline_bytes": 10}, True, ("none", "too_large")),
    ("html", {"max_inline_chars": 10}, True, ("none", "too_large")),
])
async def test_inline_availability(server, output_format, limits, inline, expected):
    for key, value in limits.items():
        setattr(server.service.pandoc.config, key, value)
    async with open_client(server) as client:
        made = await client.call_tool("convert_document", {
            "contents": MARKDOWN, "output_format": output_format, "inline": inline})
        fetched = await client.call_tool("get_document", {
            "document": made.structured_content["id"], "inline": inline})
    for result in (made, fetched):
        reply = result.structured_content
        assert (reply["inline_content"], reply["not_inline_reason"]) == expected
        if expected[0] == "none":
            assert len(result.content) == 1
        else:
            assert result.content[1].type == expected[0]


async def test_internal_error_keeps_paths_out(server, tool_discovery, caplog, monkeypatch):
    """A tool's unexpected fault reports and logs only the tool and class (R13, R14)"""
    secret = "/secret/0123456789abcdef0123456789abcdef/x.md"

    def broken(document):
        raise OSError(secret)

    monkeypatch.setattr(server.service.pandoc, "get_document", broken)
    with caplog.at_level(logging.DEBUG):
        async with open_client(server) as client:
            result = await call(client.client, tool_discovery, "get_document", {})
    assert result.is_error is True
    assert result.structured_content == {"error": {
        "code": "internal_error", "message": "get_document failed (OSError)"}}
    assert secret not in result.model_dump_json() and secret not in caplog.text


# Capability URLs stay out of the logs (R14, D11)

def test_http_run_turns_the_access_log_off(app_config, monkeypatch):
    server = make_server(app_config, mode="http", token=TOKEN)
    server.service.initialize()
    server._mcp_app = server.create_mcp_app()
    seen = {}
    monkeypatch.setattr(type(server._mcp_app), "run",
                        lambda self, **kwargs: seen.update(kwargs))
    server.run_http_transport()
    level = logging.getLevelName(logging.getLogger().getEffectiveLevel()).lower()
    assert seen == {"transport": "http", "host": app_config.server.host,
                    "port": app_config.server.port, "log_level": level,
                    "uvicorn_config": {"access_log": False}}


async def test_upload_log_has_no_filename_or_token(app_config, caplog):
    async with http_server(app_config) as (server, client, http):
        async with client:
            link = await client.call_tool("create_upload_link", {"max_files": 1})
            url = link.structured_content["upload_url"]
            token = url.rsplit("/", 1)[1]
            with caplog.at_level(logging.DEBUG):
                response = await http.post(url.removeprefix(BASE_URL),
                                           files={"file": ("quarterly-secret.md", b"# Hi")})
    assert response.status_code == 200
    # the server's lines only: the test's own httpx client logs the URL it requested
    server_log = "\n".join(r.getMessage() for r in caplog.records if r.name != "httpx")
    assert re.search(r"Stored upload [0-9a-f]{32} \(4 bytes\)", server_log)  # id and size
    assert "quarterly-secret" not in server_log and token not in server_log
    assert "/upload/" not in server_log


# Pandoc's two roles (R16, D10)

def made_by_pandoc(output_format: str) -> bytes:
    """MARKDOWN as a binary format, written by pandoc itself"""
    return subprocess.run(["pandoc", "--from", "markdown", "--to", output_format, "-o", "-"],
                          input=MARKDOWN.encode(), capture_output=True, check=True).stdout


INGEST = {
    "docx": lambda: {"contents_base64": base64.b64encode(made_by_pandoc("docx")).decode(),
                     "filename": "in.docx"},
    "epub": lambda: {"contents_base64": base64.b64encode(made_by_pandoc("epub")).decode(),
                     "filename": "in.epub"},
    "html": lambda: {"contents": "<h1>Title</h1><p>Some <em>emphasis</em></p>",
                     "input_format": "html"},
}


@pytest.mark.parametrize("source", INGEST)
async def test_ingestion_to_markdown_and_json(server, source):
    async with open_client(server) as client:
        markdown = await client.call_tool("convert_document", {
            **INGEST[source](), "output_format": "gfm"})
        ast = await client.call_tool("convert_document", {
            **INGEST[source](), "output_format": "json"})
    assert "Title" in markdown.content[1].text and "*emphasis*" in markdown.content[1].text
    assert ast.structured_content["mime_type"] == "application/json"
    assert ast.structured_content["inline_content"] == "text"
    assert "pandoc-api-version" in json.loads(ast.content[1].text)


@pytest.mark.parametrize("output_format, check", [
    pytest.param("pdf", lambda data: data[:4] == b"%PDF", marks=requires_xelatex),
    ("docx", lambda data: "emphasis" in docx_text(data)),
    ("pptx", lambda data: any(n.startswith("ppt/slides/")
                              for n in zipfile.ZipFile(io.BytesIO(data)).namelist())),
])
async def test_publishing_from_markdown(server, output_format, check):
    async with open_client(server) as client:
        result = await client.call_tool("convert_document", {
            "contents": MARKDOWN, "output_format": output_format})
    assert result.structured_content["inline_content"] == "resource"
    assert check(blob(result))


async def test_server_info_names_the_release(server):
    """serverInfo.version is the package version (R18)"""
    async with Client(server.create_mcp_app()) as client:
        assert client.server_info.version == "0.2.0"



async def test_metadata_is_exactly_what_was_stored(server):
    """get_document's metadata holds the stored meta.json keys and no others (D9)"""
    pandoc = server.service.pandoc
    upload = pandoc.store_upload(b"# Hi", "notes.md", "a" * 32)
    async with open_client(server) as client:
        made = await client.call_tool("convert_document", {
            "contents": MARKDOWN, "output_format": "html", "filters": ["pagebreak"]})
        for doc_id in (upload.id, made.structured_content["id"]):
            fetched = await client.call_tool("get_document", {"document": doc_id})
            stored = json.loads((pandoc.store.directory / doc_id / "meta.json").read_text())
            assert fetched.structured_content["metadata"] == stored


@pytest.mark.parametrize("source", ["contents", "input_path"])
async def test_debug_logs_never_pair_an_id_with_its_filename(server, tmp_path, caplog, source):
    """Even at DEBUG, no server log line names a stored document's filename (R14, D11)"""
    if source == "input_path":
        path = tmp_path / "quarterly-secret.md"
        path.write_text(MARKDOWN)
        args = {"input_path": str(path)}
    else:
        args = {"contents": MARKDOWN, "filename": "quarterly-secret.md"}
    with caplog.at_level(logging.DEBUG):
        async with open_client(server) as client:
            made = await client.call_tool("convert_document", {**args, "output_format": "html"})
    assert made.structured_content["filename"] == "quarterly-secret.html"
    server_log = "\n".join(r.getMessage() for r in caplog.records if r.name != "httpx")
    assert made.structured_content["id"] in server_log  # the id alone may be logged
    assert "quarterly-secret" not in server_log


async def test_generated_docs_describe_the_advertised_schemas(server, tool_discovery):
    """The contract docs' tool -> model map matches what the server advertises (R17)"""
    from scripts.gen_contract_docs import REPLIES

    async with Client(server.create_mcp_app()) as client:
        schemas = await contracts(client, tool_discovery)
    for name, model in REPLIES.items():
        assert schemas[name] == output_schema(model), name



async def test_debug_logs_hold_no_call_arguments(server, tool_discovery):
    """FastMCP logs call_tool arguments at DEBUG; a URL passed as `document` stays out (R14)"""
    from fastmcp.utilities.logging import temporary_log_level

    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    # on the logger that writes the line: configuring "fastmcp" replaces its own handlers
    operations = logging.getLogger("fastmcp.server.mixins.mcp_operations")
    handler = Capture(level=logging.DEBUG)
    operations.addHandler(handler)
    try:
        async with open_client(server) as client:
            made = await client.call_tool("convert_document", {
                "contents": MARKDOWN, "output_format": "html"})
            url = made.structured_content["url"]
            with temporary_log_level("DEBUG"):
                await client.call_tool("get_document", {"document": url})
    finally:
        operations.removeHandler(handler)
    # without the pin this captures "Handler called: call_tool get_document with {...url...}"
    assert not any("/documents/" in line for line in records)


async def test_upload_store_failure_keeps_the_path_out(app_config, caplog, monkeypatch):
    """An OSError while storing an upload is a 500, logged by class only (R14)"""
    secret = "/data/documents/0123456789abcdef0123456789abcdef/quarterly-secret.md"

    def full_disk(data, filename, upload_id):
        raise OSError(28, "No space left on device", secret)

    async with http_server(app_config) as (server, client, http):
        monkeypatch.setattr(server.service.pandoc, "store_upload", full_disk)
        async with client:
            link = await client.call_tool("create_upload_link", {"max_files": 1})
            with caplog.at_level(logging.DEBUG):
                response = await http.post(
                    link.structured_content["upload_url"].removeprefix(BASE_URL),
                    files={"file": ("quarterly-secret.md", b"# Hi")})
    assert response.status_code == 500
    assert "error" in response.json() and secret not in response.text
    server_log = "\n".join(r.getMessage() for r in caplog.records if r.name != "httpx")
    assert "upload failed (OSError)" in server_log and "quarterly-secret" not in server_log
