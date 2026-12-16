"""
Anticipated failures, each with a stable code (no MCP imports)

A `ToolProblem` is a `ValueError` carrying a `code` and optional caller-safe `details` (limits,
asset names, hints; never server paths or tokens). `results.finish` turns it into an error result
with the envelope `{"error": {"code", "message", "details"?}}`. Codes are only ever added.
"""

from typing import Any

# Every code a tool result can carry, with what it means: the contract docs are generated
# from this table. conversion_failed, conversion_timeout and internal_error come from
# results.finish; output_validation_failed from mcp-service-kit.
ERROR_CODES: dict[str, str] = {
    "invalid_arguments": "The arguments are wrong: a missing or extra input, invalid base64, "
                         "an empty input, an input format that can't be told, a reference that "
                         "isn't a document id or URL, a path where an asset name belongs, an "
                         "unknown asset kind, a bad metadata key, an option that doesn't apply "
                         "to the output format, or an output_path without a file name",
    "unsupported_format": "Pandoc cannot read or write the format (PDF is never readable)",
    "input_too_large": "The input, or the input and its resources, exceed the size limit; "
                       "details.limit_bytes",
    "limit_exceeded": "A count limit: resources per conversion, files per upload link, or "
                      "open upload links (wait for some to expire); details.limit",
    "document_not_found": "No stored document with that id (expired, or never stored), or "
                          "none stored yet",
    "asset_not_found": "No asset of that kind and name; details.kind and details.available",
    "duplicate_resource": "Two resources have the same file name; details.filename",
    "local_paths_disabled": "input_path or output_path on a server that doesn't allow them "
                            "(HTTP)",
    "input_file_not_found": "input_path names no file (local stdio servers)",
    "local_path_error": "input_path or output_path couldn't be read or written, e.g. "
                        "permission denied (local stdio servers)",
    "needs_http": "Upload links need the HTTP server",
    "unknown_upload": "No upload with that upload_id: unknown, expired, or lost in a server "
                      "restart",
    "conversion_failed": "Pandoc failed; the message has its error output, and details.hint a "
                         "suggestion when one applies",
    "conversion_timeout": "Pandoc did not finish within the server's timeout",
    "internal_error": "A server fault; the message names only the tool and the exception class",
    "output_validation_failed": "The server's reply broke its own output schema (reported by "
                                "mcp-service-kit); details holds the reply",
}


class ToolProblem(ValueError):
    """An anticipated failure: its message is shown as is, with a code and details"""

    code = "invalid_arguments"

    def __init__(self, message: str, **details: Any):
        super().__init__(message)
        self.details: dict[str, Any] | None = details or None


class InvalidArguments(ToolProblem):
    code = "invalid_arguments"


class UnsupportedFormat(ToolProblem):
    code = "unsupported_format"


class InputTooLarge(ToolProblem):
    code = "input_too_large"


class LimitExceeded(ToolProblem):
    code = "limit_exceeded"


class DocumentNotFound(ToolProblem):
    code = "document_not_found"


class AssetNotFound(ToolProblem):
    code = "asset_not_found"


class DuplicateResource(ToolProblem):
    code = "duplicate_resource"


class LocalPathsDisabled(ToolProblem):
    code = "local_paths_disabled"


class InputFileNotFound(ToolProblem):
    code = "input_file_not_found"


class LocalPathError(ToolProblem):
    code = "local_path_error"


class NeedsHttp(ToolProblem):
    code = "needs_http"


class UnknownUpload(ToolProblem):
    code = "unknown_upload"
