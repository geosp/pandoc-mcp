## Phase 02 impl-review, scope lens

Diff reviewed: `eed0d7d..HEAD` in /home/geo/develop/projects/pandoc-mcp. I found one Major and eight Nits, and no Blockers.

The per-call mechanisms hold at the scope the plan promises:
- **Per-call error capture:** `ToolCall` is created inside each `tool_errors` call (src/pandoc_mcp/results.py:52-62).
- **Error mapping order:** `finish` checks `ToolProblem`, then `ConversionError`, then `TimeoutError`, then `pydantic.ValidationError`, then `ValueError`/`ToolError`. Putting `ValidationError` before `ValueError` is correct, since it is a `ValueError` subclass.
- **Kit validator:** it skips `isError` results, so the error envelopes are never re-validated against the reply schemas (.venv mcp_service_kit/validation.py docstring).
- **Size and count limits:** input plus resources is checked per conversion, `MAX_RESOURCES` per conversion, `max_files` per link and `max_links` server-wide. All are unchanged, and their `details.limit` / `limit_bytes` match those scopes.
- **Access log override:** it matches the kit's `run_http_transport` body exactly, plus `uvicorn_config={"access_log": False}`.

### Major

**M1. At DEBUG, two adjacent log lines together give a new document's download URL (R14, D11)**
- **Location:** src/pandoc_mcp/runner.py:146 together with src/pandoc_mcp/pandoc_service.py:208.
- **Scenario:** an operator starts `pandoc-mcp --log-level DEBUG`, which the kit supports (mcp_service_kit/server.py:491). A client then converts an uploaded `report.docx` (id A) to html.
  - runner.py:146 logs `Running pandoc ... --output /tmp/pandoc-mcp-x/out/report.html ...`.
  - pandoc_service.py:208 then logs `Converted document A docx -> html as B (N bytes)`.
  - `out_name` is the stored filename: it is built at pandoc_service.py:125 and stored at :200.
- **Wrong outcome:** whoever can read the logs can rebuild `/documents/B/report.html`. They can very likely rebuild `/documents/A/report.docx` too, from the stem plus the logged `docx` input format.
- **Why the tests miss it:** each line passes R14's per-line rule. notes.md#r14 judged the runner line on its own ("work-dir paths, never URLs"). D11 rejects "id+filename log pairs", and here the pair is split across two consecutive lines.
- **Why the test misses it:** `test_reply_breaking_its_schema` (tests/test_protocol.py, final lines) checks only `payload["id"] in line and payload["filename"] in line` per line, even though it runs at DEBUG.
- **Test that would expose it:** capture logs at DEBUG during a conversion, join the server's lines, and assert that the result's `filename` does not appear in any line when its `id` appears in another. Alternatively, assert that the stored filename is absent from all lines.
- **Severity note:** I rated it Major because DEBUG is an option the operator is offered. If you read R14 strictly per line, or never run DEBUG in production, downgrade it.

### Nits

- **N1.** pandoc_service.py:208 with :296 (R14): `source.source` is `str(path)` for `input_path`. If a caller passes a stored file's path (`<output_dir>/<id>/<filename>`) as `input_path`, the INFO line holds the id and the filename. This happens on stdio, which "run as pandoc-mcp" covers, and on HTTP with `PANDOC_MCP_ALLOW_LOCAL_PATHS=true` (config.py:113-116). It needs a local caller, so Nit.
- **N2.** tests/test_protocol.py `ERROR_CASES["local_path_error"]` (task 5.2, R12): the transport test triggers the code with an `output_path` under a file, not "an unreadable `input_path`" as the task's Verify says. The `_read_input` OSError branch (pandoc_service.py:291-297) is only unit-tested, and that row is skipped as root (test_units.py `test_raise_sites_carry_codes`). The in-image suite runs as `--user 0`, so in-image that branch is never exercised.
- **N3.** tests/test_protocol.py `test_reply_breaking_its_schema` (R12): for `output_validation_failed`, the test goes through `call()` only, which is proxied in dynamic mode and direct in eager. No test calls this code both ways in the same mode and compares the envelopes, as R12 asks for every code in D8.
- **N4.** scripts/gen_contract_docs.py and tests/test_contract_docs.py (R17): the drift check covers `ERROR_CODES` against the docs. Nothing ties the `ToolProblem` subclasses' `code` attributes (errors.py) or `finish`'s literal codes (results.py:73-81) to `ERROR_CODES`. A new subclass with an undocumented code would pass every test.
- **N5.** results.py:80-81 (R13 vs D7): an uncoded `ValueError` from a server-side fault returns `invalid_arguments` with its raw message, not `internal_error`. Examples are a `ValueError` from a library, or `ToolResult`'s own "structured_content must be a dict" ValueError, which quotes the payload. This is by design in D7, but R13 says "an unexpected exception … returns internal_error".
- **N6.** docs/tool-contracts.md, "Sandboxing and timeouts" (D8, R17): the page says "Over HTTP, pandoc runs with `--sandbox`" and that `input_path`/`output_path` "work only on a local stdio server". In the code, sandbox is `not local_paths` (service.py:63-66), and `PANDOC_MCP_ALLOW_LOCAL_PATHS` can enable local paths on HTTP, which also turns the sandbox off. The docs describe the default, not every configuration.
- **N7.** pandoc_service.py:200 vs :211: when `output_path` fails, `local_path_error` comes back after the output is already stored. The caller gets an error with no id, and an orphan document stays in the store. This contradicts notes.md#audit ("A conversion is atomic: one input, one stored output or an error"). The ordering predates this phase; this phase gives it a code.
- **N8.** examples/contract_client.py:220-221 (R15, task 6.1): on a schema failure the client prints `e.message` from jsonschema, which can quote the failing value. If that value is an object or string holding `url` or `upload_url` (for example an `anyOf` failure), a URL is printed, breaking "never prints a URL". A kit server returns `output_validation_failed` first, so this only matters against a non-kit or misbehaving server.

### Coverage that is in place
- **R9 schemas:** compared eager `tools/list` against dynamic `search_tools` on all three transports.
- **R10 validation:** successes are validated on the parity, transport and upload-flow paths, and the contract client validates in both modes on all three transports.
- **R11 inline:** every inline case is tested for both convert and get, in the suite's mode.
- **R12 codes:** one test per code, with `conversion_timeout` included.
- **R13 internal_error:** tested with a secret path, checked against the content, the structured content and the log.
- **R14 upload log line:** a caplog test, plus the kwargs test for the access-log override.
- **R16 roles:** ingestion and publishing role tests.
- **R17 drift:** the drift test.
- **R18 version:** the `serverInfo.version` test.
