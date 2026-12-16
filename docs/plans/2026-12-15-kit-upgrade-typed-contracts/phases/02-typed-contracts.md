---
phase: 2
title: Typed tool contracts and v0.2.0 (#1)
status: in-progress
branch: feat/3-kit-upgrade-typed-contracts
base: eed0d7d61d36f1f4f2cbe2bdee77237ab56c6934
delivers: [R9, R10, R11, R12, R13, R14, R15, R16, R17, R18]
design_review: { status: passed, rounds: 2, last: 2026-12-15 }
impl_review: { status: changes-requested, rounds: 1, last: 2026-12-15 }
approved: 2026-12-15
---

# Phase 02 · Typed tool contracts and v0.2.0 (#1)

## Goal

All five tools advertise typed schemas and return validated `structuredContent`. Failures carry
stable codes, and logs hold no capability URLs. A no-LLM client drives every workflow over both
transports in both modes. The contract docs are generated, and the package is v0.2.0, ready for
the owner to tag. This phase starts from phase 01's committed, reviewed result (D1).

## Tasks

### 1. Audit

- [x] 1.1 Check notes.md#audit against the wire on phase 01's code. Capture each tool's actual `structuredContent` and content-block types in both modes, over memory and HTTP. Fix the table where it is wrong, and propose an `update` if a gap changes scope (R10). Verify: the table matches captured output for all five tools.

### 2. Reply models and schemas

- [x] 2.1 Add `src/pandoc_mcp/replies.py` with the models in notes.md#d5 and the `output_schema(Model)` helper, which advertises the schema open to added keys (D5, D6, D9). Verify: unit tests show each model rejects an unknown top-level key while building; `DocumentMetadata` accepts one; the advertised schemas have no `additionalProperties: false`; every schema property has a description.
- [x] 2.2 Each tool declares `output_schema=` from its model and builds its structured content through that model. `document_result` sets `inline_content` and `not_inline_reason`, and its text blocks are unchanged (R9, R10, R11). Verify: the existing tests pass unchanged (except `test_conversion_error_hints`, which task 3.2 rewrites); new tests cover the three inline cases of R11 and a text output above `max_inline_chars`.

### 3. Errors

- [x] 3.1 Add `src/pandoc_mcp/errors.py` with `ToolProblem(ValueError)` (`code`, optional `details`) and one subclass per code in notes.md#d8. Raise them where the table says, keeping each message. Catch `OSError` on local paths as `local_path_error`, and turn the four `ToolError` raises in the upload tools into coded problems (R12, D7, D8). Verify: `tests/test_units.py` asserts the code and the unchanged message for each raise site it reaches without pandoc.
- [x] 3.2 Rework `results.tool_errors` into notes.md#d7's `with tool_errors(tool) as call:` … `return finish(call, tool)`, with its mapping table. `internal_error` is logged by tool and exception class only. Wrap all five tools' whole bodies, and rewrite `test_conversion_error_hints` to the returned result (R12, R13, R14). Verify: a test makes a tool raise `OSError("/secret/<id>/x.md")` and sees `internal_error` with no path in the content, the structured content or the log; a `CancelledError` still propagates.

### 4. Logs

- [x] 4.1 Override `run_http_transport` with `uvicorn_config={"access_log": False}`, and drop the filename from the upload log line (R14, D11). Document that an external uvicorn serving `create_asgi_app()` must turn its access log off. Verify: a test captures the kwargs passed to `FastMCP.run` and finds the kit's `transport`, `host`, `port` and `log_level` plus `uvicorn_config={"access_log": False}`; a `caplog` test of an upload finds no filename and no `/upload/` token.

### 5. Contract tests

- [x] 5.1 Add schema tests on the phase 01 helpers, for 3 transports × 2 modes. Fetch each tool's contract the way a client does: `tools/list` in eager mode, `search_tools` in dynamic mode. Check the two dicts are equal, then validate every success with `jsonschema` (R9, R10). Verify: every success in the parity and transport tests validates.
- [x] 5.2 Add error tests: trigger each code in notes.md#d8 that the transport can reach, call it directly and proxied in both modes, and check `isError`, `error.code` and equal envelopes. A FastMCP `Client.call_tool` still raises `ToolError` with today's message (R12). Verify: there is one test per code, `conversion_timeout` included (`runner.timeout_s = 0.01`), and `local_path_error` over stdio (an unreadable `input_path`).
- [x] 5.3 Make a tool's reply break its schema by monkeypatching its model dump. Check that the kit's `output_validation_failed` comes back in both modes, with the original payload in `details` (R9). Verify: the test passes in-image, and `caplog` holds no `url` or `/documents/` from that payload (R14).
- [x] 5.4 Add role tests:
  - generate DOCX and EPUB with pandoc in the test, and use an HTML string, then convert each to `gfm` and `json`;
  - convert markdown to PDF (`%PDF`), DOCX (`word/document.xml`) and PPTX (`ppt/slides/`);
  - check that the JSON has `pandoc-api-version` and that `mime_type` is `application/json`.

  These cover R16 and D10. Verify: the tests pass in-image; PDF is skipped only when xelatex is missing.
- [x] 5.5 Add the codes to phase 01's security regression tests, through `call()` in both modes, proxied in dynamic mode and direct in eager mode (R8, R12):
  - the sandbox still succeeds, leaves an `/etc/hostname` image out and lists a warning;
  - TeX confinement gives `conversion_failed` with `details.hint`;
  - a path-like asset name gives `invalid_arguments`;
  - oversized input gives `input_too_large` with `details.limit_bytes`.

  Verify: the tests pass in-image.

### 6. Client, docs and version

- [x] 6.1 Add `examples/contract_client.py` with `run_contract`-style helpers, following the kit's recipe. It needs mode detection, exact-name search, direct or proxied calls, `jsonschema` checks and branching on `isError` and `error.code`. It never reads `content[0]`; it reads the document block only as data. Its scenario follows R15. Over HTTP only, it also downloads the `inline=false` result by URL and checks its size; over stdio and memory, it checks only that `url` is present. Its CLI takes `--url` with the token from the environment, or `--stdio-command` (default `python -m pandoc_mcp.server --mode stdio`), and it never prints a URL (R15, D12). Add the `examples` mount to the in-image test command in README, ARCHITECTURE and notes.md#in-image-test-command. Verify: `tests/test_contract_client.py` runs it over memory, HTTP and stdio × 2 modes in-image.
- [x] 6.2 Add `scripts/gen_contract_docs.py` (with `--check`), and `docs/tool-contracts.md`, which holds:
  - the generated field tables per reply and the generated error-code table;
  - how discovery works;
  - inline versus URL transfer, and which content block holds the document;
  - upload links;
  - the JSON AST version and fidelity limits (PDF can't be read; layout is lost in DOCX→markdown);
  - sandboxing and timeouts;
  - versioning (additive-only codes);
  - "Migrating to 0.2.0" with rollback.

  Link it from the README and ARCHITECTURE (R17, D13). Add the `scripts` mount to the in-image test command, as in 6.1. Verify: a test runs `gen_contract_docs.py --check`; editing a model description without regenerating fails it.
- [x] 6.3 Set the version to 0.2.0, have `service_version` read the package metadata, and add `CHANGELOG.md` with a 0.2.0 section covering the discovery default, schemas, codes, logs and migration (R18, D15). Verify: a test reads `serverInfo.version == "0.2.0"`; `uv lock --check` passes after the version bump.
- [x] 6.4 Update `docs/ARCHITECTURE.md`: the module table and diagram gain `replies.py` and `errors.py`, `results.py` becomes "error mapping (`tool_errors`/`finish`) and inline content", and "Extending" says a new tool declares `output_schema=output_schema(Model)`, runs its body in `tool_errors`/`finish`, and raises coded `ToolProblem`s (D5, D7). Verify: no ARCHITECTURE.md line describes the old raising `tool_errors()`.

### 7. Verification

- [x] 7.1 Rebuild the image, so its version metadata says 0.2.0. Then run the checks and record each command and result (D14):
  - the in-image suite in both modes, with notes.md's command;
  - `uv run ruff check`;
  - `uv lock --check`;
  - `uv run scripts/gen_contract_docs.py --check`.

  Verify: all pass, and the counts are recorded.
- [x] 7.2 Do the live run: rebuild the image and start a container with a throwaway token, then run the example client:
  - over HTTP in dynamic mode and, after a restart with `MCP_TOOL_DISCOVERY=eager` set only in the container's environment, in eager mode;
  - over stdio with `--stdio-command "docker run -i --rm pandoc-mcp pandoc-mcp --mode stdio --tool-discovery <mode>"`, in both modes.

  Then repeat the curl check from notes.md#r14 and grep `docker logs` for `/upload/` and `/documents/` (R14, R15). Verify: the client exits 0 in all four runs; the logs hold neither path; the record (no token, no URLs) goes in the PR.
- [ ] 7.3 Commit, then run `/impl-review` for phase 02 and settle every Blocker and Major. Verify: `reviews.md` records phase 02 impl-review as passed.
