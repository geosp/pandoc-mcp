"""
Shared helpers for the tools: error mapping and turning a stored document
into MCP content

Every tool runs its whole body inside `with tool_errors(tool) as call:`, stores its success in
`call.result`, and returns `finish(call, tool)`. A raise can't carry structured content, so a
failure is returned as an error result with the envelope `{"error": {"code", "message",
"details"?}}`; FastMCP clients still raise ToolError with the same message.
"""

import logging
import traceback
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator

import pydantic
from fastmcp.exceptions import ToolError
from fastmcp.tools import ToolResult
from fastmcp.utilities.types import File
from mcp_types import TextContent

from .config import PandocConfig
from .documents import StoredDocument
from .errors import ToolProblem
from .replies import DocumentReply, InlineContent, NotInlineReason
from .runner import ConversionError, ConversionTimeout

# (marker in pandoc's error output, hint); the first match is shown
LATEX_HINTS = [
    ("openin_any", "The input tries to read a file outside its own directory (e.g. raw LaTeX "
                   "\\input or \\include), which this server does not allow."),
    ("select a different --pdf-engine", "The PDF engine is not installed on the server."),
    (".sty' not found", "The document needs a LaTeX package that is not installed on the server."),
    ("Undefined control sequence", "The input contains LaTeX the engine does not understand."),
    ("Unicode character", "Try a defaults file that uses xelatex with a font covering the text."),
]


logger = logging.getLogger(__name__)


@dataclass
class ToolCall:
    """A guarded tool call: its success result, or the exception that failed it"""

    result: ToolResult | None = None
    exc: Exception | None = None


@contextmanager
def tool_errors(tool: str) -> Iterator[ToolCall]:
    """Guard a whole tool body; `finish` then returns its result or the mapped error.
    Only Exceptions are caught: cancellation still reaches the runner, which kills pandoc."""
    call = ToolCall()
    try:
        yield call
    except Exception as e:  # noqa: BLE001 - finish() reports it; never re-raised
        call.exc = e


def finish(call: ToolCall, tool: str) -> ToolResult:
    """The call's success result, or the error result for the exception it caught"""
    if call.exc is None:
        if call.result is None:
            raise RuntimeError(f"{tool} set no result")
        return call.result
    e = call.exc
    if isinstance(e, ToolProblem):
        return error_result(e.code, str(e), e.details)
    if isinstance(e, ConversionError):
        message = f"Pandoc failed: {_trim(str(e))}"
        hint = next((hint for marker, hint in LATEX_HINTS if marker in str(e)), None)
        return error_result("conversion_failed", f"{message} {hint}" if hint else message,
                            {"hint": hint} if hint else None)
    if isinstance(e, ConversionTimeout):  # not any TimeoutError: an OS one may name a path
        return error_result("conversion_timeout",
                            f"{e}. Try a smaller document or a simpler output format.")
    if isinstance(e, pydantic.ValidationError):  # a reply model drifted: the server's bug
        return _internal_error(tool, e)
    if isinstance(e, (ValueError, ToolError)):
        return error_result("invalid_arguments", str(e))
    return _internal_error(tool, e)


def error_result(code: str, message: str, details: dict[str, Any] | None = None) -> ToolResult:
    error: dict[str, Any] = {"code": code, "message": message}
    if details:
        error["details"] = details
    return ToolResult(content=[TextContent(type="text", text=message)],
                      structured_content={"error": error}, is_error=True)


def _internal_error(tool: str, e: Exception) -> ToolResult:
    """A server fault, reported and logged by class and stack frames only: its message may hold
    a stored document's path, which is a capability URL's id and filename"""
    name = type(e).__name__
    frames = "".join(traceback.format_tb(e.__traceback__))
    logger.error(f"tool {tool} failed ({name})\n{frames}")
    return error_result("internal_error", f"{tool} failed ({name})")


def document_result(
    config: PandocConfig,
    document: StoredDocument,
    data: bytes,
    text: str | None,
    summary: list[str],
    reply: type[DocumentReply],
    fields: dict[str, Any],
    inline: bool,
) -> ToolResult:
    """Summary text, then the document inline (as text, or as an embedded file) if allowed.
    The structured content is `reply` built from the document, how it came back, and `fields`."""
    lines = list(summary)
    content: list[Any] = []
    inline_content: InlineContent = "none"
    not_inline_reason: NotInlineReason | None = None

    if not inline:
        lines.append("(Not returned inline; download it from the URL.)")
        not_inline_reason = "not_requested"
    elif text is not None and len(text) <= config.max_inline_chars:
        content.append(TextContent(type="text", text=text))
        inline_content = "text"
    elif text is None and len(data) <= config.max_inline_bytes:
        content.append(File(data=data, name=document.filename)
                       .to_resource_content(mime_type=document.mime_type))
        lines.append(f"The file is attached as an embedded resource ({document.mime_type}).")
        inline_content = "resource"
    else:
        lines.append("(Too large to return inline; download it from the URL.)")
        not_inline_reason = "too_large"

    structured = reply(
        id=document.id,
        url=document.url,
        filename=document.filename,
        mime_type=document.mime_type,
        size=document.size,
        inline_content=inline_content,
        not_inline_reason=not_inline_reason,
        **fields,
    ).structured()
    return ToolResult(content=[TextContent(type="text", text="\n".join(lines)), *content],
                      structured_content=structured)


def _trim(message: str, limit: int = 2000) -> str:
    return message if len(message) <= limit else "..." + message[-limit:]
