import asyncio
import errno
import inspect
import logging
import os
import re
import time
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError
from mcp_service_kit.validation import OUTPUT_VALIDATION_FAILED
from pydantic import ValidationError

from pandoc_mcp import results
from pandoc_mcp.assets import AssetLibrary
from pandoc_mcp.config import PandocConfig
from pandoc_mcp.documents import DocumentStore, safe_filename
from pandoc_mcp.errors import ERROR_CODES, ToolProblem
from pandoc_mcp.pandoc_service import PandocService
from pandoc_mcp.replies import (
    AssetInfo,
    ConvertReply,
    DocumentMetadata,
    GetDocumentReply,
    ListAssetsReply,
    UploadedFile,
    UploadLinkReply,
    UploadStatusReply,
    output_schema,
)
from pandoc_mcp.results import finish, tool_errors
from pandoc_mcp.runner import (
    ConversionError,
    ConversionTimeout,
    PandocInfo,
    PandocRunner,
    base_format,
    extension_for,
    is_binary,
    mime_type_for,
)
from pandoc_mcp.uploads import UploadLinks

from .conftest import ASSETS_DIR


def test_format_helpers():
    assert base_format("markdown+smart-raw_tex") == "markdown"
    assert extension_for("gfm") == "md" and extension_for("docx") == "docx"
    assert extension_for("html5+smart") == "html" and extension_for("plain") == "txt"
    assert is_binary("docx") and is_binary("pdf") and not is_binary("html")
    assert mime_type_for("pdf") == "application/pdf" and mime_type_for("rst") == "text/plain"


def test_safe_filename():
    assert safe_filename("../../etc/passwd") == "passwd"
    assert safe_filename("C:\\x\\report.docx") == "report.docx"
    assert safe_filename("a;rm -rf.md") == "a_rm -rf.md"
    assert safe_filename("..") == "document"


def test_assets_resolve_by_name_only():
    assets = AssetLibrary(ASSETS_DIR)
    assert assets.resolve("defaults", "academic-pdf").name == "academic-pdf.yaml"
    assert assets.resolve("filters", "pagebreak.lua").path.suffix == ".lua"
    assert assets.resolve("defaults", "academic-pdf.yaml").description.startswith("Academic")
    for bad in ("../defaults/academic-pdf.yaml", "/etc/passwd", ".hidden", ""):
        with pytest.raises(ValueError):
            assets.resolve("defaults", bad)
    with pytest.raises(ValueError, match="available: academic-pdf.yaml"):
        assets.resolve("defaults", "missing")


def test_non_executable_json_filter_is_ignored(tmp_path):
    (tmp_path / "filters").mkdir()
    script = tmp_path / "filters" / "tweak.py"
    script.write_text("#!/usr/bin/env python3\n")
    assets = AssetLibrary(tmp_path)
    assert assets.of_kind("filters") == []
    os.chmod(script, 0o755)
    assert [a.name for a in assets.of_kind("filters")] == ["tweak.py"]


def test_document_store_roundtrip_and_purge(tmp_path):
    store = DocumentStore(tmp_path, "http://h:1/")
    doc = store.save(b"hello", "../x/notes.md", {"format": "markdown"})
    assert doc.filename == "notes.md" and doc.url == f"http://h:1/documents/{doc.id}/notes.md"
    assert store.get(doc.id).path.read_bytes() == b"hello"
    assert store.metadata(doc)["format"] == "markdown"
    assert store.path_for(doc.id, "notes.md") == doc.path
    assert store.path_for(doc.id, "other.md") is None
    assert store.get("../" + doc.id) is None
    assert store.latest().id == doc.id

    old = time.time() - 10 * 86400
    os.utime(doc.path.parent, (old, old))
    assert store.purge(7) == 1 and store.get(doc.id) is None


@pytest.mark.parametrize("stderr, hint", [
    ("xelatex: Not reading from /etc/passwd (openin_any = p)\n! LaTeX Error: File not found",
     "outside its own directory"),
    ("xelatex not found. Please select a different --pdf-engine or install xelatex",
     "PDF engine is not installed"),
    ("! LaTeX Error: File `fancy.sty' not found.", "LaTeX package"),
    ("something else", None),
])
def test_conversion_error_hints(stderr, hint):
    with tool_errors("convert_document") as call:
        raise ConversionError(stderr)
    result = finish(call, "convert_document")
    message = result.content[0].text
    assert result.is_error is True
    assert result.structured_content["error"]["code"] == "conversion_failed"
    assert result.structured_content["error"]["message"] == message
    assert message.startswith("Pandoc failed:")
    if hint:
        assert hint in message
        details_hint = result.structured_content["error"]["details"]["hint"]
        assert hint in details_hint and message.endswith(details_hint)
    else:
        assert message == f"Pandoc failed: {stderr}"
        assert "details" not in result.structured_content["error"]


def test_upload_links():
    now = [0.0]
    links = UploadLinks(ttl_s=600, max_links=2, clock=lambda: now[0])
    token, grant = links.create(max_files=2)
    assert token not in links._by_token and links.for_token(token) is grant
    assert links.for_token(token + "x") is None

    links.record(grant, "a" * 32)
    links.record(grant, "b" * 32)
    assert links.for_token(token) is None  # used up
    assert links.get(grant.upload_id).files == ["a" * 32, "b" * 32]

    links.create(max_files=1)
    with pytest.raises(ValueError, match="Too many open upload links"):
        links.create(max_files=1)

    now[0] = 601  # expired: links close, grants stay readable for a day
    other, _ = links.create(max_files=1)
    assert links.for_token(other) is not None and links.expired(grant)
    assert links.get(grant.upload_id) is grant
    now[0] = 601 + 24 * 3600
    assert links.get(grant.upload_id) is None


# Reply models (D5, D9)

REPLY_MODELS = [ConvertReply, GetDocumentReply, ListAssetsReply, UploadLinkReply,
                UploadStatusReply]


@pytest.mark.parametrize("model", REPLY_MODELS + [AssetInfo, UploadedFile])
def test_reply_models_forbid_unknown_keys(model):
    with pytest.raises(ValidationError, match="extra"):
        model.model_validate({"surprise": 1})


def test_document_metadata_keeps_unknown_and_only_stored_keys():
    metadata = DocumentMetadata.model_validate({"tool": "upload", "format": None, "later": 1})
    assert metadata.model_dump(mode="json", exclude_unset=True) == {
        "tool": "upload", "format": None, "later": 1}


def _schema_nodes(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _schema_nodes(value)
    elif isinstance(node, list):
        for value in node:
            yield from _schema_nodes(value)


@pytest.mark.parametrize("model", REPLY_MODELS)
def test_advertised_schemas_are_open_and_described(model):
    schema = output_schema(model)
    assert schema["type"] == "object"
    for node in _schema_nodes(schema):
        assert node.get("additionalProperties") is not False
        for name, prop in node.get("properties", {}).items():
            assert prop.get("description"), name
            assert {"type", "anyOf", "$ref"} & prop.keys(), name


# Error codes (R12, R13, D7, D8)

def _service(tmp_path, local_paths=True):
    config = PandocConfig(output_dir=tmp_path / "store", assets_dir=ASSETS_DIR)
    config.max_input_bytes = 100
    runner = PandocRunner()
    runner.info = PandocInfo("3", frozenset({"markdown", "html"}), frozenset({"html"}))
    store = DocumentStore(tmp_path / "store", "http://h:1")
    store.ensure_directory()
    return PandocService(config, runner, store, AssetLibrary(ASSETS_DIR), local_paths, False)


def _raise_sites(tmp_path):
    """(what is called, code, part of today's message, details) for each raise site"""
    svc = _service(tmp_path)
    http = _service(tmp_path, local_paths=False)
    stored = svc.store.save(b"x", "a.png")
    twin = svc.store.save(b"x", "a.png")
    pdf = svc.store.save(b"%PDF", "a.pdf", {"output_format": "pdf"})
    unreadable = tmp_path / "secret.md"
    unreadable.write_text("x")
    unreadable.chmod(0)
    big = tmp_path / "big.md"
    big.write_text("x" * 200)
    read = svc._read_input

    def convert(**args):
        return asyncio.run(svc.convert("html", **args))

    return [
        (lambda: read(None, None, None, str(big), None), "input_too_large",
         "Input is larger than 100 bytes", {"limit_bytes": 100}),
        (lambda: convert(contents_base64="aGk="), "invalid_arguments",
         "Cannot tell the input format", None),
        (lambda: convert(contents="x", reference_doc="default"), "invalid_arguments",
         "reference_doc only applies", None),
        (lambda: convert(contents="x", metadata={"bad key": "v"}), "invalid_arguments",
         "Invalid metadata key", None),
        (lambda: read(None, None, None, None, None), "invalid_arguments", "Pass exactly one of",
         None),
        (lambda: read(None, "%%%", None, None, None), "invalid_arguments", "not valid base64",
         None),
        (lambda: read("", None, None, None, None), "invalid_arguments", "Input is empty", None),
        (lambda: read("x" * 101, None, None, None, None), "input_too_large",
         "Input is larger than 100 bytes", {"limit_bytes": 100}),
        (lambda: read(None, None, pdf.id, None, None), "unsupported_format",
         "Pandoc cannot read PDF documents", None),
        (lambda: http._read_input(None, None, None, "/x.md", None), "local_paths_disabled",
         "input_path is not available", None),
        (lambda: read(None, None, None, str(tmp_path / "none.md"), None), "input_file_not_found",
         "Input file not found", None),
        (lambda: read(None, None, None, str(unreadable), None), "local_path_error",
         "Permission denied", None),
        (lambda: http._write_local("/x", b"x"), "local_paths_disabled",
         "output_path is not available", None),
        (lambda: svc._write_local(str(tmp_path), b"x"), "invalid_arguments",
         "output_path must include a file name", None),
        (lambda: svc._write_local(str(unreadable / "out.html"), b"x"), "local_path_error",
         "secret.md", None),
        (lambda: svc._read_resources(["x"] * 21, 0), "limit_exceeded",
         "At most 20 resources", {"limit": 20}),
        (lambda: svc._read_resources(["0" * 32], 0), "document_not_found",
         "to use as a resource", None),
        (lambda: svc._read_resources([stored.id, twin.id], 0), "duplicate_resource",
         "Two resources are named 'a.png'", {"filename": "a.png"}),
        (lambda: svc._read_resources([stored.id], 100), "input_too_large",
         "Input and resources together", {"limit_bytes": 100}),
        (lambda: svc.get_document("0" * 32), "document_not_found", "No stored document", None),
        (lambda: _service(tmp_path / "empty").get_document(None), "document_not_found",
         "No documents stored yet", None),
        (lambda: svc.get_document("nope"), "invalid_arguments", "Not a document id", None),
        (lambda: svc.runner.check_formats("docx", "html"), "unsupported_format",
         "Pandoc cannot read 'docx'", None),
        (lambda: svc.runner.check_formats("markdown", "pdf"), "unsupported_format",
         "Pandoc cannot write 'pdf'", None),
        (lambda: svc.assets.resolve("defaults", "../x"), "invalid_arguments", "not a path",
         None),
        (lambda: svc.assets.resolve("nonsense", "x"), "invalid_arguments", "Unknown asset kind",
         None),
        (lambda: svc.assets.resolve("defaults", "missing"), "asset_not_found",
         "No defaults asset named 'missing'",
         {"kind": "defaults", "available": ["academic-pdf.yaml", "report-html.yaml"]}),
        (lambda: _full_links().create(1), "limit_exceeded", "Too many open upload links",
         {"limit": 1}),
    ]


def _full_links():
    links = UploadLinks(ttl_s=600, max_links=1)
    links.create(1)
    return links


def test_raise_sites_carry_codes(tmp_path):
    for raise_it, code, message, details in _raise_sites(tmp_path):
        if message == "Permission denied" and os.geteuid() == 0:
            continue  # root reads a mode-0 file (the in-image run); the write row still runs
        with tool_errors("convert_document") as call:
            raise_it()
        error = finish(call, "convert_document").structured_content["error"]
        assert (error["code"], error.get("details")) == (code, details), message
        assert message in error["message"]


def test_uncoded_failures(tmp_path):
    """A bare ValueError or a raised ToolError keeps its text as invalid_arguments; pandoc's
    timeout keeps today's text; a reply-model drift is the server's internal_error"""
    for exc, code, text in [
        (ValueError("bad"), "invalid_arguments", "bad"),
        (ToolError("nope"), "invalid_arguments", "nope"),
        (ConversionTimeout("Pandoc did not finish within 1 s"), "conversion_timeout",
         "Pandoc did not finish within 1 s. Try a smaller document or a simpler output format."),
    ]:
        with tool_errors("t") as call:
            raise exc
        result = finish(call, "t")
        assert result.structured_content["error"] == {"code": code, "message": text}
        assert result.content[0].text == text
    with tool_errors("list_assets") as call:
        ListAssetsReply.model_validate({})
    assert finish(call, "list_assets").structured_content["error"] == {
        "code": "internal_error", "message": "list_assets failed (ValidationError)"}


def test_internal_error_hides_its_message(caplog):
    secret = "/data/documents/0123456789abcdef0123456789abcdef/report.docx"
    with caplog.at_level(logging.DEBUG), tool_errors("get_document") as call:
        raise OSError(secret)
    result = finish(call, "get_document")
    assert result.structured_content["error"] == {
        "code": "internal_error", "message": "get_document failed (OSError)"}
    assert secret not in repr(result.content) and secret not in caplog.text
    assert "get_document failed (OSError)" in caplog.text and "test_units.py" in caplog.text


async def test_cancellation_is_not_caught():
    with pytest.raises(asyncio.CancelledError):
        with tool_errors("convert_document"):
            raise asyncio.CancelledError


def test_os_timeout_is_an_internal_error(caplog):
    """An OS-level ETIMEDOUT is a TimeoutError too, but not pandoc's: no path, no retry hint"""
    secret = "/data/documents/0123456789abcdef0123456789abcdef/report.docx"
    with caplog.at_level(logging.DEBUG), tool_errors("get_document") as call:
        raise OSError(errno.ETIMEDOUT, "Connection timed out", secret)
    result = finish(call, "get_document")
    assert result.structured_content["error"] == {
        "code": "internal_error", "message": "get_document failed (TimeoutError)"}
    assert secret not in caplog.text and "get_document failed (TimeoutError)" in caplog.text


def test_pandoc_timeout_is_conversion_timeout():
    with tool_errors("convert_document") as call:
        raise ConversionTimeout("Pandoc did not finish within 1 s")
    assert finish(call, "convert_document").structured_content["error"]["code"] == \
        "conversion_timeout"


@pytest.mark.parametrize("where", ["input", "output"])
def test_local_path_checks_are_guarded(tmp_path, monkeypatch, where):
    """A permission error while checking the caller's path is local_path_error (as root too)"""
    svc = _service(tmp_path)

    def denied(self):
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "is_file" if where == "input" else "is_dir", denied)
    with tool_errors("convert_document") as call:
        if where == "input":
            svc._read_input(None, None, None, str(tmp_path / "locked" / "in.md"), None)
        else:
            svc._write_local(str(tmp_path / "locked" / "out.html"), b"x")
    error = finish(call, "convert_document").structured_content["error"]
    assert error["code"] == "local_path_error" and "Permission denied" in error["message"]


@pytest.mark.parametrize("where", ["input", "output"])
def test_unknown_home_is_local_path_error(tmp_path, where):
    svc = _service(tmp_path)
    with tool_errors("convert_document") as call:
        if where == "input":
            svc._read_input(None, None, None, "~nosuchuser-pandoc/in.md", None)
        else:
            svc._write_local("~nosuchuser-pandoc/out.html", b"x")
    assert finish(call, "convert_document").structured_content["error"]["code"] == \
        "local_path_error"


def test_every_code_is_documented():
    """Codes raised by the error classes, by finish, and by the kit are all in ERROR_CODES"""
    def subclasses(cls):
        for sub in cls.__subclasses__():
            yield sub
            yield from subclasses(sub)
    raised = {cls.code for cls in subclasses(ToolProblem)}
    mapped = set(re.findall(r'error_result\("(\w+)"', inspect.getsource(results)))
    assert {"conversion_failed", "conversion_timeout", "internal_error"} <= mapped
    assert raised | mapped | {OUTPUT_VALIDATION_FAILED} == set(ERROR_CODES)


async def test_cancelling_a_running_conversion_cancels_the_call(tmp_path, monkeypatch):
    """A cancellation while pandoc runs reaches the caller as a cancellation (D7)"""
    svc = _service(tmp_path)
    started = asyncio.Event()

    async def slow_run(*args, **kwargs):
        started.set()
        await asyncio.sleep(60)

    monkeypatch.setattr(svc.runner, "run", slow_run)

    async def tool_body():
        with tool_errors("convert_document") as call:
            await svc.convert("html", contents="# Hi")
        return finish(call, "convert_document")

    task = asyncio.create_task(tool_body())
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not list((tmp_path / "store").iterdir())  # nothing was stored
