# Notes · Kit v0.4.0 upgrade and typed tool contracts

## Baseline

Measured on 2026-12-15 at `cbe8023`:

- **Local run:** `uv run pytest -q` gives 10 passed and 36 skipped. Pandoc, XeLaTeX and mmdc aren't
  installed on the dev machine.
- **In-image run:** `pandoc-mcp:latest` (pandoc 3.12.1, XeLaTeX from TeX Live 2025, mmdc 11.17.0)
  with `docker run --rm --user 0 -v $PWD/tests:/app/tests:ro -v $PWD/src:/app/src:ro pandoc-mcp sh -c 'uv sync --frozen -q && uv run --frozen pytest -q -p no:cacheprovider'`
  gives **46 passed**.
- **Lock:** mcp-service-kit 0.1.0 (`1c9a7b1`), fastmcp 4.1.3, mcp and mcp-types 2.3.0.
- **Repository:** no git tags, no GitHub releases, no `.github/`. `service_version` is hard-coded
  to `"0.1.0"` in `server.py`.

## Spike: kit v0.4.0 with the code unchanged

This was a throwaway copy in the scratchpad, not the repo. The pin was changed and the lock was
refreshed with `uv lock --upgrade-package fastmcp --upgrade-package mcp --upgrade-package mcp-types`.
It resolved the kit at `v0.4.0#a90a076f` and fastmcp **4.2.10**, with mcp and mcp-types still at 2.3.0.

- **In-image, dynamic (the new default):** 45 passed, 1 failed. Only `test_tools_and_instructions`
  failed: it lists the tools and gets `search_tools`, `call_tool` and `get_instructions`. Direct
  `tools/call` of a hidden tool still works in dynamic mode, so every other test passes unchanged.
- **In-image, `MCP_TOOL_DISCOVERY=eager`:** 46 passed. No tool declares an `outputSchema` yet, so
  the 0.4 validator has nothing to check, and the upgrade is behavior-neutral apart from the
  default mode.

## Probe: the kit's contract mechanics with a `ToolResult` tool

The probe was a toy service on kit 0.4.0 / fastmcp 4.2.10, in-memory, in both modes. Results:

- `@mcp.tool(output_schema=Model.model_json_schema())` on a tool that returns `ToolResult`
  advertises the schema in `tools/list` (eager) and in the `search_tools` entry (dynamic).
- A legacy tool, returning `ToolResult` with no `output_schema`, advertises `outputSchema: None`.
- **Direct versus proxied:** a success with `[TextContent, EmbeddedResource]` comes back equal both
  ways: `content` types `['text', 'resource']`, `isError` false.
- **Malformed structured content:** it becomes `isError: true` with
  `error.code == "output_validation_failed"` in both modes.
- **A returned coded error** (`ToolResult(is_error=True, structured_content={"error": …})`):
  direct equals proxied, and the envelope comes through unchanged.
- **FastMCP's own failures stay text-only**, with `structuredContent: None`. That covers an
  unknown tool (`Error calling tool 'call_tool': Unknown tool: 'nope'`) and bad arguments.
- **Default bootstrap text:** "Probe server.\n\nThis server's tools are not listed in full. To use
  them: 1. Call get_instructions …".
- The FastMCP client logs "Tool X not listed by server, cannot validate any structured content"
  when it directly calls a tool that dynamic mode hides. That is a harmless client-side log.

## Kit changes

What each release from 0.2 to 0.4 changes, from the kit's CHANGELOG at `v0.4.0`, and what it needs
here.

| Kit | Change | What it needs in pandoc-mcp |
| --- | --- | --- |
| 0.2.0 | HTTP refuses to start when auth is on and `create_auth_provider()` returns None | Nothing new: `validate_configuration` already refuses a missing token, and the provider exists when a token is set (`server.py:76-87`). R7 tests both. |
| 0.2.0 | `http_endpoint_url()`; docs say `/mcp`, not `/mcp/` | Nothing; `/mcp` is already documented |
| 0.2.1 | `MCP_TRANSPORT` selects the transport when `--mode` is absent | The Dockerfile's comment "--mode is required: the CLI default (stdio) overrides MCP_TRANSPORT" goes stale; task 01/4.1 corrects it. `CMD` keeps `--mode http`. |
| 0.3.0 | Dynamic discovery by default; `get_instructions`; `bootstrap_instructions()` hook; `--tool-discovery` and `--tool-search-max-results` default to `None`, so the environment isn't overwritten | Bootstrap text (task 2.2); mode-aware tests (task 2.1); docs. No pandoc tool uses a reserved name (`search_tools`, `call_tool`, `get_instructions`). |
| 0.3.0 | A proxied call runs middleware twice | Nothing: pandoc installs no middleware |
| 0.4.0 | Typed tools' output is validated server-side; FastMCP capped `>=4.1.3,<4.3`; exact-name search | The pin (task 1.1). Pandoc has no typed tools until phase 02, so validation is a no-op in phase 01 (Spike). No response cache needs flushing. |

## Audit

This is the wire contract today, from the code at `cbe8023` and the spike. Every tool returns
`ToolResult`, so none advertises an `outputSchema`. Every failure is a raised `ToolError` (text
only) or an uncaught exception.

| Tool | `structuredContent` keys today | Content blocks | Failures today | Gaps |
| --- | --- | --- | --- | --- |
| `convert_document` | `id`, `url`, `filename`, `mime_type`, `size`, `format`, `warnings` (list of str), `saved_to` (str or null) | [0] summary text; [1] document text, or an embedded resource (base64 blob, mimeType), when inline | `ValueError`, `ConversionError` or `TimeoutError` → `ToolError` text via `tool_errors()` | no schema; inline availability only in prose; no codes |
| `get_document` | `id`, `url`, `filename`, `mime_type`, `size`, `metadata` (the stored `meta.json`, free-form) | same as convert | `ValueError` → `ToolError` | no schema; `metadata` untyped; inline in prose; no codes |
| `list_assets` | `pandoc_version` (str or null), `pdf_engine`, `mermaid` (bool), `filters`, `defaults`, `reference_docs`, `templates` (each a list of `{name, description or null}`) | [0] text listing | none expected | no schema |
| `create_upload_link` | `upload_url`, `upload_id`, `expires_in_s` (float), `max_files` (int) | [0] text with the link and a curl line | `ToolError` (no HTTP, over the limit, too many links) | no schema; no codes |
| `check_upload` | `files` (list of `{id, filename, size, url}`), `remaining` (int), `expired` (bool) | [0] text | `ToolError` (unknown or expired upload_id) | no schema; no codes |

Other facts the contract depends on:

- **Pagination:** none anywhere. `list_assets` is bounded by the admin's assets directory, and
  `check_upload` by `upload_link_max_files` (at most 50).
- **Partial failures:** none. A conversion is atomic: one input, one stored output or an error.
- **Empty results:** `check_upload` returns `files: []`. `list_assets` returns empty lists.
  `get_document()` with no documents stored is a failure ("No documents stored yet").
- **Inline rules** (`results.document_result`):
  - text output is inlined when it is at most `max_inline_chars` (50,000);
  - binary output is inlined as an embedded resource when it is at most `max_inline_bytes` (5 MB);
  - otherwise, and always when `inline=false`, only the id and URL come back.
  The text-versus-binary split comes from `runner.BINARY_FORMATS` (for convert) or
  `TEXT_EXTENSIONS` (for get).
- **JSON AST:** `json` is not in `BINARY_FORMATS`, so it is text. Its extension is `json` and its
  MIME type `application/json`. On pandoc 3.12.1, `printf '# T\n\nhello\n' | pandoc -t json`
  starts `{"pandoc-api-version":[1,23,1,2],"meta":{},"blocks":[…`.

## D2 · Dependency mechanics

- Edit `[project].dependencies`: `"fastmcp>=4.1.3,<4.3"` and
  `"mcp-service-kit @ git+https://github.com/geosp/mcp-service-kit@v0.4.0"`. Keep
  `allow-direct-references`. ScanScribe pins the same way.
- Then run `uv lock --upgrade-package fastmcp --upgrade-package mcp --upgrade-package mcp-types`,
  followed by `uv lock --check`.
- Add `jsonschema>=4.20` to the `dev` group. Tests and the example import it directly, and the kit
  already requires it at runtime.
- The Dockerfile needs no change: it already has `git`, and runs `uv sync --frozen --no-dev`.

## D4 · How the tests reach each mode and transport

- `tests/conftest.py` adds `--tool-discovery {dynamic,eager}` (default `dynamic`). The
  `app_config` fixture sets `config.server.tool_discovery` from it, and it also deletes
  `MCP_TOOL_DISCOVERY` and `MCP_TOOL_SEARCH_MAX_RESULTS` alongside the variables it already
  deletes.
- **Memory:** `fastmcp.Client(server.create_mcp_app())`.
- **Streamable HTTP:** this follows the kit's own `tests/test_contract.py::asgi_transport`, over
  the real Streamable HTTP protocol with the bearer token and no socket. Run the app's lifespan
  first, as `tests/test_server.py::http_server` does today. The pieces:
  - `server.create_asgi_app()`;
  - `StreamableHttpTransport("http://pandoc.test:8301/mcp", auth=token, httpx_client_factory=…)`;
  - a factory that returns `httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app))`.
- **stdio:** `StdioTransport(sys.executable, ["-m", "pandoc_mcp.server", "--mode", "stdio", "--tool-discovery", mode])`.
  It runs with an env holding `PANDOC_MCP_OUTPUT_DIR=<tmp>` and `PANDOC_MCP_ASSETS_DIR=<repo>/assets`,
  and with no `MCP_*` variables. It needs pandoc, so it runs in the in-image suite.
- **Which mode the protocol tests use:**
  - They take their mode as a parameter and pin it in their own server config, so the
    `--tool-discovery` option doesn't change them.
  - They are marked to run only when the option is `dynamic`, the default. That keeps them from
    running twice in the eager pass.
  - The parity tests (direct versus proxied) always use dynamic mode.
- **Call helper:** `call(client, mode, name, args)` returns the raw `CallToolResult` from
  `call_tool_mcp`. In dynamic mode it goes through `call_tool` with `{name, arguments}`; in eager
  mode it calls the tool directly.

## In-image test command

The image holds only `src` and `assets` (Dockerfile `COPY` lines). The rest is mounted, so one
command runs everything. Mount only folders that exist: Docker creates a missing bind source as an
empty root-owned folder in the repo. So phase 01 mounts `src`, `tests` and `docs`, and phase 02
adds `examples` (task 6.1) and `scripts` (task 6.2) when it creates them. The image is tagged
`pandoc-mcp:test`, never `latest`, so a test run on a deploy host can't replace the image compose
deploys or the one Rollout step 2 tags for rollback (impl-review I2). Rebuild the image after any
change to `pyproject.toml` or `uv.lock`: the version metadata and the dependencies come from the
build. The final form, after phase 02:

```bash
docker build -t pandoc-mcp:test . && docker run --rm --user 0 \
  -v $PWD/src:/app/src:ro -v $PWD/tests:/app/tests:ro -v $PWD/examples:/app/examples:ro \
  -v $PWD/scripts:/app/scripts:ro -v $PWD/docs:/app/docs:ro pandoc-mcp:test \
  sh -c 'uv sync --frozen -q && uv run --frozen pytest -q -p no:cacheprovider --tool-discovery dynamic \
         && uv run --frozen pytest -q -p no:cacheprovider --tool-discovery eager'
```

## D5 · Reply models

`src/pandoc_mcp/replies.py`:

- **`DocumentReply`** holds the shared fields: `id`, `url`, `filename`, `mime_type`, `size`,
  `inline_content`, `not_inline_reason`.
- **`ConvertReply(DocumentReply)`** adds `format`, `warnings` and `saved_to` (`str | None`, always
  present).
- **`GetDocumentReply(DocumentReply)`** adds `metadata: DocumentMetadata`.
  - `DocumentMetadata` has `extra="allow"` and these optional keys, each typed `X | None` (uploads
    store `format: null` for unknown extensions): `created`, `tool`,
    `source`, `input_format`, `output_format`, `format`, `upload_id`, `defaults`,
    `reference_doc`, `template`, `filters`, `resources`, `mermaid`, `warnings`.
  - These are exactly the keys `PandocService.convert`, `store_upload` and `DocumentStore.save`
    write today.
- **`ListAssetsReply`** has `pandoc_version: str | None`, `pdf_engine`, `mermaid: bool`, and
  `filters`, `defaults`, `reference_docs` and `templates`, each a `list[AssetInfo{name, description: str | None}]`.
- **`UploadLinkReply`** has `upload_url`, `upload_id`, `expires_in_s: float` and `max_files: int`.
- **`UploadStatusReply`** has `files: list[UploadedFile{id, filename, size, url}]`,
  `remaining: int` and `expired: bool`.

Rules:

- Top-level models use `extra="forbid"` while building, so a builder can't emit a stray key.
  `DocumentMetadata` allows extra keys (D9).
- The advertised schema is `Model.model_json_schema()` with every `additionalProperties: false`
  removed. That is the mx-transcription approach: a key added in a later release then validates
  against a schema a client cached from this one, as CONTRACT.md's "Additive" versioning needs. A
  helper `output_schema(Model)` in `replies.py` does it, and the docs say so.
- Every field has a `description`.
- Top-level replies dump with `model_dump(mode="json")`. Every key present today stays present,
  nulls included, so the existing equality assertions, such as check_upload's empty reply, still hold.
- `metadata` dumps with `exclude_unset=True`, so it holds exactly the keys stored in `meta.json`,
  as today, and never 14 added nulls.
- Nested models produce `$defs`, which FastMCP inlines in every schema it sends, in both modes.
  `output_schema()` inlines them the same way, with FastMCP's own `dereference_refs`, so the
  advertised schema equals `output_schema(Model)` exactly and the docs are generated from it
  (impl-review I50, I79).

## D7 · How a tool turns failures into results

This follows ScanScribe's `results.py`, written as plain pseudo-code:

```python
async def convert_document(...) -> ToolResult:
    with tool_errors("convert_document") as call:   # captures any Exception, never re-raises
        result = await pandoc.convert(...)
        call.result = document_result(...)          # reply building is inside the guard too
    return finish(call, "convert_document")         # the success, or the mapped error result
```

`finish` maps the exception it caught:

| Caught | Result |
| --- | --- |
| `ToolProblem` (from `errors.py`) | its `code`, its message as the text, `details` if any |
| `ConversionError` | `conversion_failed`, today's "Pandoc failed: …" text plus the hint; `details.hint` when one matched |
| `ConversionTimeout` (the runner's, a `TimeoutError` subclass) | `conversion_timeout`, today's text (no `details`). Any other `TimeoutError`, such as an OS-level ETIMEDOUT that names a path, is `internal_error` (impl-review I45) |
| `pydantic.ValidationError` | `internal_error`: the reply model drifted (a server bug, not the caller's) |
| any other `ValueError` | `invalid_arguments` with its message, which is today's behavior for every `ValueError` |
| a raised `ToolError` | `invalid_arguments` with its text. A safety net: task 3.1 turns today's four raises (check_upload/tool.py:37, create_upload_link/tool.py:31,35,39) into coded `ToolProblem`s |
| any other `Exception` | `internal_error`, text "`<tool> failed (<ExceptionClass>)`" |

- **What is never caught:** `BaseException` that isn't an `Exception`. So `CancelledError` still
  reaches `runner.py:159-161`, which kills pandoc.
- **Logging:** `internal_error` is logged as `tool <name> failed (<ExceptionClass>)`, followed by
  `traceback.format_tb(exc.__traceback__)`: the file, line and source of each frame. The exception
  message and `exc_info` are never logged. An `OSError` on `<output_dir>/<id>/<filename>` would
  otherwise put the id and the filename in the log (R14), while the frames hold only code
  locations, so a server bug can still be debugged.
- **The existing unit test:** `tests/test_units.py::test_conversion_error_hints` asserts that
  `tool_errors()` raises `ToolError`. It is rewritten to assert that the returned result has code
  `conversion_failed`, the same message and the hint.
- **FastMCP clients:** `Client.call_tool` raises `ToolError(<text>)` for any `isError` result, so
  callers that catch `ToolError` see today's messages unchanged.

## D8 · Error inventory

Each message stays as it is today. "Raised by" names the function that raises it.

| Code | Raised by (message today, shortened) | `details` |
| --- | --- | --- |
| `invalid_arguments` | `_read_input`: "Pass exactly one of …", "contents_base64 is not valid base64", "Input is empty"; `convert`: "Cannot tell the input format", "Invalid metadata key", "reference_doc only applies to docx, odt and pptx output"; `_write_local`: "output_path must include a file name"; `_document_id`: "Not a document id or URL from this server"; `AssetLibrary.resolve`: "Invalid … name … not a path", "Unknown asset kind" | — |
| `unsupported_format` | `runner.check_formats`: "Pandoc cannot read/write '…'"; `_read_input`: "Pandoc cannot read PDF documents" | — |
| `input_too_large` | `_read_input` and `_read_resources`: "… larger than N bytes" | `limit_bytes` |
| `limit_exceeded` | `_read_resources`: "At most 20 resources per conversion"; `create_upload_link`: "max_files can be at most N"; `UploadLinks.create`: "Too many open upload links" | `limit` |
| `document_not_found` | `get_document`: "No stored document '…'", "No documents stored yet"; `_read_resources`: "No stored document '…' to use as a resource" | — |
| `asset_not_found` | `AssetLibrary.resolve`: "No {kind} asset named '…' (available: …)" | `kind`, `available` |
| `duplicate_resource` | `_read_resources`: "Two resources are named '…'" | `filename` |
| `local_paths_disabled` | `_read_input` and `_write_local`: "input_path/output_path is not available on this server" | — |
| `input_file_not_found` | `_read_input`: "Input file not found: …" (stdio only) | — |
| `local_path_error` | `_read_input` and `_write_local`: an `OSError` (permission, is-a-directory, …) on the caller's `input_path` or `output_path`, now caught and raised with `str(e)`, today's text minus FastMCP's prefix (stdio only; the paths are the caller's own) | — |
| `needs_http` | `create_upload_link`: "Upload links need the HTTP server …" | — |
| `unknown_upload` | `check_upload`: "Unknown or expired upload_id '…'" (also on stdio, where no upload exists) | — |
| `conversion_failed` | `ConversionError` → "Pandoc failed: … {hint}" | `hint` (only when one matched) |
| `conversion_timeout` | the runner's `ConversionTimeout` → "Pandoc did not finish within N s. Try a smaller …" | — |
| `internal_error` | a reply-model `ValidationError` or any non-`ValueError` exception → "<tool> failed (<ExceptionClass>)", logged by class only (notes.md#d7) | — |
| `output_validation_failed` | the kit, when a reply breaks its schema | the kit's `structured_content` |

- **check_upload on stdio:** it keeps today's message, "Unknown or expired upload_id '…'", under
  `unknown_upload`, so R12 holds with no exception. `needs_http` is raised only by
  `create_upload_link`.
- **Pydantic argument errors:** schema violations such as `max_files: 0` or `wait_s: 500` are
  rejected by FastMCP before the tool runs. They stay text-only, as CONTRACT.md documents.

## R14 · Capability URLs in logs today

The check ran on 2026-12-15 with `docker run -d -e PANDOC_MCP_TOKEN=<throwaway> -p 127.0.0.1:18301:8301 pandoc-mcp`,
then `curl` to `/upload/FAKE-CAPABILITY-TOKEN-123` and to
`/documents/0123456789abcdef0123456789abcdef/report.docx`. `docker logs` showed:

```text
INFO:     172.17.0.1:50486 - "GET /upload/FAKE-CAPABILITY-TOKEN-123 HTTP/1.1" 404 Not Found
INFO:     172.17.0.1:50500 - "GET /documents/0123456789abcdef0123456789abcdef/report.docx HTTP/1.1" 404 Not Found
```

- **App log lines:** `service.py:162` logs `Stored upload {id} ({filename}, …)`, and the id plus the
  filename rebuild the download URL. `pandoc_service.py:197` logs the id and the source, but no
  filename. `runner.py:144` logs pandoc's arguments at DEBUG: work-dir paths, never URLs.
- **The fix in the references:** ScanScribe (`server.py:150`) and mx-transcription
  (`server.py:171`) both override `run_http_transport` with `uvicorn_config={"access_log": False}`.
- **Verifying the fix:**
  - a unit test captures the kwargs that `FastMCP.run` receives;
  - a `caplog` test checks the upload route's log line;
  - the phase 02 live run repeats the curl check above against the new image.
