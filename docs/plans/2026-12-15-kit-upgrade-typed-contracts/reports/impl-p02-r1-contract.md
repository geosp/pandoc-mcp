I found no Blockers, 2 Majors and 16 Nits.

**Scope.** I reviewed phase 02 (R9–R18) against plan.md, phases/02-typed-contracts.md and notes.md. The range was `git diff eed0d7d` (commits 7aca2b9 and 4774f00), read only. Repository: /home/geo/develop/projects/pandoc-mcp.

## Promise map

| Promise | Enforced at | Test that fails without it |
| --- | --- | --- |
| R9: typed object schema on all five tools, same in both modes | each `features/*/tool.py` has `@mcp.tool(output_schema=output_schema(Model))`; `replies.py:814-825` | `test_protocol.py::test_contracts_match_across_modes`; `test_units.py::test_advertised_schemas_are_open_and_described` |
| R10: successes validate | the models in `replies.py` | `validate()` calls in the `test_protocol.py` parity, transport and upload tests |
| R10: empty check_upload reply unchanged | `check_upload/tool.py:236-241` | `test_server.py:273` |
| R11: inline availability | `results.py:950-966` | `test_server.py::test_inline_availability` (all 4 cases, convert and get) |
| R12: each anticipated failure carries a code | `errors.py` and the raise sites; `results.finish` | `test_units.py::test_raise_sites_carry_codes`; `test_protocol.py::test_error_codes` (one case per code, direct and proxied, plus the `ToolError` check) |
| R13: `internal_error` without the exception text | `results.py:926-932` | `test_units.py::test_internal_error_hides_its_message`; `test_server.py::test_internal_error_keeps_paths_out` |
| R14: access log off | `server.py:101-113` | `test_http_run_turns_the_access_log_off` |
| R14: upload log line has no filename | `service.py:162-164` | `test_upload_log_has_no_filename_or_token` |
| R14: no capability URLs in the logs (real container) | — | covered only by the live run recorded in reviews.md |
| R15: example client | `examples/contract_client.py` | `test_contract_client.py` |
| R16: ingestion and publishing | — | `test_ingestion_to_markdown_and_json`; `test_publishing_from_markdown` |
| R17: generated docs cannot drift | `scripts/gen_contract_docs.py` | `test_contract_docs.py` |
| R18: serverInfo version | `server.py:86-88` | `test_server_info_names_the_release` |
| D7: cancellation still propagates | — | `test_cancellation_is_not_caught` |
| D7: `ValidationError` becomes `internal_error` | — | `test_uncoded_failures` |
| D5: models forbid unknown keys; advertised schema is open | `replies.py` | `test_reply_models_forbid_unknown_keys`; `test_advertised_schemas_are_open_and_described` |

D3, D6, D10, D11, D12, D13, D14 and D15 are each met.

## Major

**M1 · D9 / R10 / D5: nothing tests that `get_document.metadata` holds only the stored keys**
- **Location:** `src/pandoc_mcp/replies.py:766-768`. `GetDocumentReply.structured()` overrides the dump with `metadata.model_dump(mode="json", exclude_unset=True)`.
- **Failure scenario:** someone deletes the override, or the base `_Reply.structured()` changes. A stored upload's `meta.json` is `{"created", "tool", "format", "upload_id"}`. `get_document` would then return `metadata` with all 14 known keys, 10 of them `null`. That breaks D9 ("it shows exactly the stored keys") and R10 ("keeps each key and meaning"). Every test still passes:
  - `test_units.py::test_document_metadata_keeps_unknown_and_only_stored_keys` calls `DocumentMetadata.model_dump` directly, not `GetDocumentReply.structured()`.
  - `test_server.py:128` reads only `["output_format"]`.
  - The parity tests compare direct with proxied, which would be equally wrong.
  - The example only does `.get("output_format")`.
- **Test that would expose it:** fetch a stored upload or conversion with `get_document`. Assert that `structured_content["metadata"] == json.loads(meta.json)`, or at least that no key is `None` unless it is stored as `null`.

**M2 · R12 / D8: the code at one raise site is never asserted**
- **Location:** `src/pandoc_mcp/features/create_upload_link/tool.py:37-38`, `raise LimitExceeded(f"max_files can be at most {limit}", limit=limit)`.
- **Failure scenario:** change it to `InvalidArguments(...)`, or drop `limit=limit`. Calling `create_upload_link {"max_files": 4}` with `upload_link_max_files=3` would return the wrong code, or no `details.limit`, and no test fails:
  - `test_server.py:303` only checks that `ToolError` matches "at most 3".
  - `ERROR_CASES["limit_exceeded"]` (`test_protocol.py`) triggers the resources limit instead.
  - `_raise_sites` in `test_units.py` doesn't include this site.

  Every other raise site in the D8 table has a code assertion.
- **Test that would expose it:** in `test_upload_link_expires_and_limits`, call `call()` and assert `error == {"code": "limit_exceeded", "message": "max_files can be at most 3", "details": {"limit": 3}}`.

## Nits

- **`server.py:101-113`, D3:** `run_http_transport` copies the body of the kit's version (`.venv/.../mcp_service_kit/server.py:339-354`) and only adds `uvicorn_config`. If the kit adds a keyword argument, the override silently drops it. Calling `super().run_http_transport()` with `self._mcp_app.run` wrapped would reuse the kit's code instead. Also, `test_server.py:424` checks `"log_level": seen["log_level"]`, which is always true, so the log level is never actually checked.
- **`errors.py:68-93` vs the `code =` attributes (`errors.py:96-151`) and the literal codes in `results.py:906-932`, R17:** the codes live in two places. A new `ToolProblem` subclass without an `ERROR_CODES` entry is left out of the docs, and `test_every_code_and_reply_field_is_documented` only loops over `ERROR_CODES`. A cross-check against `ToolProblem.__subclasses__()` would catch it. `"output_validation_failed"` also repeats the kit's `validation.OUTPUT_VALIDATION_FAILED` constant.
- **`scripts/gen_contract_docs.py:29-35`, R17:** `REPLIES` repeats which model each tool uses, which `features/*/tool.py` already declares. If a tool switches models, the docs keep showing the old one and `--check` passes. No test compares `output_schema(REPLIES[name])` with the schema the server advertises.
- **Observability, R14:** the `caplog` tests can't see `fastmcp.*` log records. `fastmcp/utilities/logging.py:70` sets `propagate = False`, and caplog listens on the root logger. Only the live run of `docker logs` covers FastMCP's own lines.
- **`service.py:113`, R14 "never":** these HTTP routes run outside `tool_errors`. If a purge deletes a file between `path_for` and sending it, Starlette raises `RuntimeError("File at path <output_dir>/<id>/<filename> does not exist.")` (`starlette/responses.py:358`). uvicorn then logs that error with the id and filename. An `OSError` from `store_upload` in the upload route is logged the same way. Both are rare races, which is why this is a Nit.
- **`runner.py:146` and `pandoc_service.py:208`, R14:** at DEBUG, the "Running pandoc" line holds the stored filename (`--output …/out/<name>`) and the next line holds its id. That keeps the "one log line" wording, but the two lines can be matched up.
- **`test_protocol.py` `_file_as_folder`, task 5.2:** `local_path_error` over stdio is triggered by writing an `output_path` under an existing file, not by "an unreadable `input_path`" as the task says. The likely reason is that the in-image suite runs as root, which can read a mode-0 file. The unreadable-input case is only in `test_units`, which skips it under root.
- **`examples/contract_client.py:221`, R15 "never prints a URL":** the client prints `jsonschema.ValidationError.message`, which quotes the failing value. A malformed `files[]` item would print its `url`. Uncaught exceptions also print full tracebacks.
- **R15:** the CLI's `--url` path (real `StreamableHttpTransport`, token read from the environment) is only exercised in the live run. The tests call `run_scenario()` directly over HTTP.
- **`examples/contract_client.py:40`, task 6.1:** the default command is `{sys.executable} -m …`, not `python -m …`. `shlex.split` on it breaks if the interpreter path contains a space.
- **`docs/tool-contracts.md` (Errors section):** the example envelope says "20000000 bytes", but the default is 20971520 (`config.py:48`).
- **`results.py:908-910`, D7/R13:** every `TimeoutError` maps to `conversion_timeout` with `str(e)` in the message, and `TimeoutError` is an `OSError`. A filesystem ETIMEDOUT naming a store path would reach the caller's text. This matches the D7 table, so it is a Nit.
- **`pandoc_service.py` (`Path(input_path).expanduser()`, not in the try):** `input_path="~nosuchuser/x.md"` raises `RuntimeError`. The caller gets `internal_error` instead of a code that tells them their own path is wrong.
- **`results.py:68`:** `assert call.result is not None` is stripped under `python -O`, so `finish` would return `None`.
- **Task 1.1:** notes.md#audit is unchanged in the diff. I can't confirm that the wire capture was done or that it matched the table.
- **Test duplication:**
  - `test_server.py::failure` repeats the assertions in `test_protocol.py::test_error_codes`.
  - The PDF case of `test_publishing_from_markdown` overlaps `test_server.py:225` (`test_markdown_to_pdf`).
  - In eager mode, `list_assets` and `get_document` replies are never checked with `jsonschema` by the tests. This is low risk because the kit validates on the server in both modes, as `test_reply_breaking_its_schema` shows.
