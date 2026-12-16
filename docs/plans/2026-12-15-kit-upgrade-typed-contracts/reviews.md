# Reviews · Kit v0.4.0 upgrade and typed tool contracts

## 2026-12-15 · design-review · plan · round 1 · changes-requested
Reviewers: fresh reader ✅ · codebase fit ✅ · zoom out ✅ (reports in `reports/design-r1-*.md`; the fresh reader's was re-typed after `save-report` refused twice)

| ID | Sev | Lens | Finding | Resolution |
| --- | --- | --- | --- | --- |
| F1 | Major | codebase fit, zoom out | In-image suite can't see `examples/`, `scripts/`, `docs/`; 7.1 runs on a stale image, so the R18 version test fails | fixed: notes.md#in-image-test-command; P01 4.1, 5.1; P02 7.1 rebuilds first |
| F2 | Major | codebase fit | R15 / 6.1 require a download by URL over stdio and memory, where nothing serves `/documents` | fixed: R15; P02 6.1 (download over HTTP only) |
| F3 | Major | codebase fit | D8's check_upload-on-stdio message change contradicts R12 ("message equals today's text") | fixed: notes.md#d8 (stdio keeps today's message under unknown_upload) |
| F4 | Major | codebase fit, zoom out | D7: a `@contextmanager` can't return a result; it doesn't wrap whole tool bodies; uncoded `ValueError` mapping and `test_conversion_error_hints` are unaddressed | fixed: D7, notes.md#d7 (finish() shape, mapping table, test rewrite); P02 3.2 |
| F5 | Major | codebase fit | Logging `internal_error` with its traceback can log `<id>/<filename>` paths, breaking R14 | fixed: D11, notes.md#d7 (log class only); P02 3.2 verify |
| F6 | Major | zoom out | Rollout: no previous image to roll back to; eager mode is the operator's setting, not consumers'; rollback order versus mx-knowledge unstated | fixed: Rollout & rollback steps 2-5 |
| F7 | Major | fresh reader | Summary omits phase 01's auth work (R7) and the R13 behavior change; R→phase mapping is only partial | fixed: Summary (auth, internal_error, R ranges); Phases intro |
| F8 | Major | fresh reader | "The five tools" are never named | fixed: Terms (the five tools) |
| F9 | Major | fresh reader | R12 tests "each code's trigger", but the triggers live only in notes.md#d8 and R12 doesn't point there | fixed: R12 points to notes.md#d8 |
| F10 | Major | fresh reader | `conversion_failed` keeps pandoc stderr (may hold paths) while R13 hides exception text; the tension is unexplained | fixed: D8 (why conversion_failed keeps stderr) |
| F11 | Major | fresh reader | R14's "no log line" rule has scenarios only for the access-log paths | fixed: R14 scenarios for upload and internal_error logs |
| F12 | Major | fresh reader | The Phases table doesn't say where the phase files are | fixed: Phases intro links phase files |
| F13 | Major | fresh reader | Whether FastMCP 4.2.10 is covered by the kit rests on notes.md | fixed: D2 quotes the kit's CI policy and the 4.2.8 fallback |
| F14 | Nit | structure | plan.md is 264 body lines (budget 250) | accepted: 288 body lines; the excess is 18 Rs + 15 Ds of structure, evidence already in notes.md |
| F15 | Nit | codebase fit | R6 scenario asks for `outputSchema` in phase 01, before schemas exist | fixed: R6 |
| F16 | Nit | codebase fit | Phase 01 delivers R8, but its TeX and timeout regression tests sit in phase 02 task 5.5 | fixed: P01 3.6 (TeX, timeout, limits); P02 5.5 adds codes only |
| F17 | Nit | codebase fit | `INSTRUCTIONS` lacks the "download URLs are shared secrets" rule that R4 requires of the bootstrap text | fixed: P01 2.2 adds the shared-secret line to INSTRUCTIONS |
| F18 | Nit | codebase fit | R9 "a type for every field" conflicts with pydantic's `anyOf`/`$ref` | fixed: R9 |
| F19 | Nit | codebase fit, zoom out | `DocumentMetadata` must accept `null` (uploads store `format: None`) and dump without adding keys | fixed: D9, notes.md#d5 (X | None, exclude_unset) |
| F20 | Nit | codebase fit | `ToolProblem` (task 3.1) is undefined in the plan | fixed: D7, P02 3.1 define ToolProblem |
| F21 | Nit | codebase fit | Tests will import `httpx2`, which isn't declared in the dev group | fixed: P01 1.1 adds httpx2 |
| F22 | Nit | codebase fit | `docker compose config` verify needs `PANDOC_MCP_TOKEN` set | fixed: P01 4.1 verify sets PANDOC_MCP_TOKEN |
| F23 | Nit | codebase fit | 5.5 says the sandbox "refuses" `/etc/hostname`; it omits the image and warns | fixed: P02 5.5 (image omitted, warning listed) |
| F24 | Nit | zoom out | The 4.1 verify should assert every kwarg the kit passes to `run`; R14 doesn't hold under an external uvicorn | fixed: D11, P02 4.1 (all kwargs; external uvicorn documented) |
| F25 | Nit | zoom out | D4: the mode is both a pytest option and a test parameter; tests could run twice or in the wrong mode | fixed: D4, notes.md#d4 (protocol tests pin mode, default pass only) |
| F26 | Nit | zoom out | No decision says why the dynamic default is accepted rather than defaulting to eager | fixed: D3 (#2 requires dynamic; eager default rejected) |
| F27 | Nit | fresh reader | Undefined terms: impl-review, document block, references, `service_version`, `tool_search_max_results` | fixed: Terms |
| F28 | Nit | fresh reader | R10 "keep today's keys" versus the keys R11 adds | fixed: R10 (new keys only add) |
| F29 | Nit | fresh reader | R7, R8, R10, R12 and R13 each hold more than one rule | accepted: each is one behavior seen from several sides; splitting renumbers every phase reference |
| F30 | Nit | fresh reader | Restatements (D1 three times; discovery break four times); D14 doesn't cite #2's criterion; where release commands are drafted | fixed: Summary, What changes, D14, Rollout step 1 |

## 2026-12-15 · design-review · plan · round 2 · changes-requested
Reviewers: fresh reader ✅ · codebase fit ✅ · zoom out ✅ (reports in `reports/design-r2-*.md`; the fresh reader's was re-typed after `save-report` refused twice). Independence note: the codebase-fit and zoom-out reviewers read earlier reports under `reports/`, which sits inside the plan folder.

| ID | Sev | Lens | Finding | Resolution |
| --- | --- | --- | --- | --- |
| F9 | Major | fresh reader | Reopened: R12's code triggers are still readable only in notes.md#d8 | contested: the per-code trigger table is evidence and mechanics, which writing.md puts in notes.md; R12 links notes.md#d8 and D8 lists the code set; codebase fit found the table complete |
| F31 | Major | codebase fit, zoom out | R5 "results are equal" can't hold: each call mints new ids, URLs, tokens and docx timestamps; FastMCP's own failure text differs by path | fixed: R5 normalizes minted ids, URLs and the docx (compared by `word/document.xml`) and excludes FastMCP's own failures; P01 3.2 |
| F32 | Major | codebase fit, zoom out | Nothing proves `MCP_TOOL_DISCOVERY=eager` from the environment reaches the server through the CLI and Docker | fixed: P01 4.1 checks eager set only through the container environment; P02 7.2 runs eager via `.env` and asserts five tools |
| F33 | Major | zoom out | Rollback: retagging `latest` is unsafe to repeat and may not be the running image; compose can't start `0.1.0` as written | fixed: Rollout tags the running container's image id as `pandoc-mcp:0.1.0`, rolls back with `docker tag … :latest && docker compose up -d --no-build` |
| F34 | Major | zoom out | `internal_error` logged by class only leaves nothing to debug from | fixed: D11 and notes.md#d7 log the tool, class and stack frames (`traceback.format_tb`), not the message; R14 scenario 3 |
| F35 | Major | zoom out | OSErrors on caller-supplied local paths (stdio) become `internal_error` and lose their message | fixed: new code `local_path_error` in D8 and notes.md#d8; P02 4.1 and 5.2 |
| F36 | Major | codebase fit, zoom out | ARCHITECTURE.md's Extending section and module table go stale after phase 02 | fixed: P02 6.4 updates ARCHITECTURE.md's module table, diagram and Extending section |
| F37 | Major | fresh reader | Where the migration notes live is never stated | fixed: Summary and R17 name `docs/tool-contracts.md` ("Migrating to 0.2.0") and `CHANGELOG.md` |
| F38 | Major | fresh reader | Summary omits the compatibility guarantees (keys, text, `ToolError` still raised) | fixed: Summary "Compatible otherwise" bullet; R12 scenario 2 |
| F39 | Major | fresh reader | D7: where `tool_errors`/`finish` live, and whether they're new, is unstated | fixed: D7 says both live in `results.py`; `tool_errors` rewritten, `finish` new |
| F40 | Major | fresh reader, codebase fit, zoom out | R8 scenario 2 runs upload/download over stdio, but R15 and task 3.5 say HTTP only | fixed: R8 runs upload and download over HTTP only |
| F41 | Major | fresh reader, codebase fit | D3 "only these overrides" versus D15 changing `service_version` and six existing overrides | fixed: D3 "adds only two hook overrides", keeps the existing ones, and names the `service_version` change |
| F42 | Major | fresh reader | What the 0.1→0.3 kit changes require isn't stated; only 0.3→0.4 migration is cited | fixed: D3 links the new notes.md#kit-changes table (0.2.0 to 0.4.0); P01 4.1 fixes the stale Dockerfile comment |
| F43 | Major | fresh reader | R16 has no stated goal | fixed: R16 states its goal; Why has an R16 bullet |
| F44 | Nit | codebase fit, zoom out | 5.5 "proxied in both modes": eager has no proxied call | fixed: P02 5.5 "through `call()`, proxied in dynamic mode and direct in eager mode" |
| F45 | Nit | codebase fit, zoom out | Risks bullet 2: drift maps to `internal_error`, not `output_validation_failed` | fixed: Risks bullet 2 says `internal_error` |
| F46 | Nit | codebase fit, zoom out | `details.timeout_s` has no source inside `finish()` | fixed: notes.md#d8 drops timeout `details` |
| F47 | Nit | codebase fit, zoom out | notes.md#d7 has no row for a leftover raised `ToolError` | fixed: notes.md#d7 adds a `ToolError` row; P02 4.1 converts the four upload-tool raises |
| F48 | Nit | codebase fit, zoom out | `test_tools_and_instructions` also asserts `contents_base64` in the init instructions | fixed: P01 2.1 asserts the instructions per mode |
| F49 | Nit | codebase fit, zoom out | 3.4 doesn't check the kit's `--no-auth` warning | fixed: R7 scenario and P01 3.4 check the warning with `caplog` |
| F50 | Nit | zoom out | Timeout fixture "1 s with a slow filter" is flaky; set `runner.timeout_s` tiny | fixed: P01 3.6 and P02 5.2 set `runner.timeout_s = 0.01` |
| F51 | Nit | zoom out | Rollout doesn't warn the restart drops open upload links and in-flight conversions | fixed: Rollout restarts while idle and says why |
| F52 | Nit | zoom out | 5.3 doesn't check the `output_validation_failed` payload (holds `url`) stays out of logs | fixed: P02 5.3 asserts `caplog` holds no `url` or `/documents/` |
| F53 | Nit | zoom out | `extra="forbid"` advertises `additionalProperties: false`, so added keys break clients holding the old schema | fixed: D5 advertises schemas open to added keys via `output_schema(Model)`; P02 2.1 verifies |
| F54 | Nit | codebase fit | The client's CLI has no way to name the stdio command for the live Docker run | fixed: P02 6.1 adds `--stdio-command`; P02 7.2 uses it |
| F55 | Nit | fresh reader | Undefined terms: names-not-paths, sandbox, TeX confinement, kit's warning, kit's recipe, admin's assets, caller-safe, meta.json/store, PR hand-off, "progressive" | fixed: Terms define store, assets, sandbox / TeX confinement, caller-safe, progressive; the rest reworded in place |
| F56 | Nit | fresh reader | R14's "never" versus D11's external-uvicorn exception | fixed: R14 scoped to the server run as `pandoc-mcp` |
| F57 | Nit | fresh reader | R11/D6: large text output and get_document's `inline` not covered | fixed: D6 `too_large` covers text output and get_document |
| F58 | Nit | fresh reader | Assumption "schemas change nothing LLM clients see" overstates | fixed: Assumptions reworded (LLM clients see only the added schema and fields) |
| F59 | Nit | fresh reader | Impact's `.env.example`/compose not tied to an R or D; R10 uses undefined `N` | fixed: Impact ties `.env.example`/compose to D4; R10 says `<max_files>` |
| F60 | Nit | fresh reader | R7 "either mode" ambiguous; stdio no-token rule has no scenario | fixed: R7 says "either discovery mode" and adds a stdio no-token scenario |
| F61 | Nit | fresh reader | Readability: D2, D3, D4, D5, D8 wording; repeats (D1/log, D10/non-goal, internal_error log) | fixed: D2, D3, D4, D5, D8 reworded; repeats removed |
| F62 | Nit | fresh reader | R4, R9, R14, R16 hold more than one rule | accepted: each of R4, R9, R14 and R16 is one observable contract with several scenarios; splitting adds IDs without adding checks |
| F63 | Nit | fresh reader | Summary omits R16, the upload log line and the rollback image tag | fixed: Summary mentions R16, capability URLs leaving the logs and the rollback image tag |

## 2026-12-15 · approved · plan
Approved by the owner (`/impl-plan approve`). Approves phases 01 and 02 too, because both have `design_review.status: passed` (round 2). Order (D1): phase 02 starts only after phase 01 passes its tests and impl-review.

## 2026-12-15 · verification · phase 01
Run on branch `feat/3-kit-upgrade-typed-contracts` before the phase 01 commit (task 5.1; D14: no CI, recorded runs).

| Check | Command | Result |
| --- | --- | --- |
| In-image suite, dynamic | README's in-image command (rebuild, then `pytest --tool-discovery dynamic`) | 96 passed |
| In-image suite, eager | same command, `pytest --tool-discovery eager` | 53 passed, 43 skipped (the protocol tests, which run only in the dynamic pass) |
| Lint | `uv run ruff check` | All checks passed |
| Lock | `uv lock --check` | passed; kit `v0.4.0#a90a076`, fastmcp 4.2.10 |
| Eager mode from the environment | the image run with `MCP_TOOL_DISCOVERY=eager` and `PANDOC_MCP_TOKEN` only, CMD `pandoc-mcp --mode http` | `tools/list` = the five tools; without the variable, `call_tool`, `get_instructions`, `search_tools` |
| Compose | `PANDOC_MCP_TOKEN=x docker compose config` | `MCP_TOOL_DISCOVERY: dynamic` passed through |

Image versions: pandoc 3.12.1, mcp-service-kit 0.4.0, fastmcp 4.2.10.

## 2026-12-15 · impl-review · phase 01 · round 1 · changes-requested
Diff base: `cbe8023` (phase `base:`) to `c28847f`, working tree clean. Reviewers: contract ✅ · failure ✅ · scope ✅ (reports in `reports/impl-p01-r1-*.md`, kept outside the repo until the review ended).

| ID | Sev | Lens | Finding | Resolution |
| --- | --- | --- | --- | --- |
| I1 | Major | contract, scope, failure | R8/D4: pre-existing tests in `test_server.py` and `test_mermaid.py` call tools directly, so the dynamic pass never exercises `call_tool` for them; ARCHITECTURE.md claims they use `call()` | fixed: `tests/protocol.py` `ModeClient`/`open_client`; `test_server.py` and `test_mermaid.py` call through it; pinned by `test_server.py::test_calls_take_the_modes_path` (fails with direct calls in the dynamic pass) |
| I2 | Major | failure | Rollout/R3: the documented in-image command builds `pandoc-mcp:latest`, the tag compose deploys, so running tests on a deploy host stages an unreleased build and spoils the 0.1.0 rollback tag | fixed: README, ARCHITECTURE and notes.md#in-image-test-command build `pandoc-mcp:test`; decision log |
| I3 | Major | contract, failure | R7: the empty-token branch (`PANDOC_MCP_TOKEN=` from `.env.example`) of the fail-closed check is untested; `make_server` turns `""` into None | fixed: `make_server` keeps `""`; `test_protocol.py::test_http_without_token_refuses_to_start[*-empty]` (fails if the check is reduced to `token is None`) |
| I4 | Nit | contract, failure, scope | R7/D4: the stdio test child still loads the repo-root `.env` via the kit's `load_dotenv()` outside the image; docstring overstates isolation | fixed: `stdio_env` sets `PANDOC_MCP_TOKEN=""` so `load_dotenv` can't inject a developer's token; docstring says why |
| I5 | Nit | contract, scope | R3: the true default (no mode set anywhere) is never tested | fixed: `test_protocol.py::test_default_mode_is_dynamic` and `test_stdio_without_flag_uses_dynamic` |
| I6 | Nit | contract | R5: `create_upload_link` has no failure parity case | fixed: `upload link` parity case (fails on memory and stdio, succeeds over HTTP) |
| I7 | Nit | contract, scope | R8: transport test repeats assertions rather than comparing with the in-memory result | fixed: `test_protocol.py::test_conversions_match_in_memory` compares HTTP and stdio with memory, docx byte count normalized |
| I8 | Nit | contract | D3: `BOOTSTRAP_INSTRUCTIONS` copies the kit's discovery preamble instead of building on `discovery.bootstrap_instructions()`; line over 100 chars | fixed: `server.py` builds on `discovery.bootstrap_instructions()` + `BOOTSTRAP_RULES`; `test_server.py::test_bootstrap_instructions` checks the kit prefix |
| I9 | Nit | contract | 3.1: two in-process HTTP harnesses (`http_server` on httpx, `connect` on httpx2) | accepted: the old `http_server` harness tests the HTTP routes with an in-process MCP client; `connect()` tests the transport; merging them is churn without a promise |
| I10 | Nit | contract | 3.6: new oversize and filters-path tests duplicate existing ones | fixed: max-input and filters-path tests folded into the existing tests; defaults/template rows added to the bad-request table |
| I11 | Nit | contract | 3.1: `MARKDOWN`, docx extraction, `BASE_URL`/`TOKEN` literals duplicated | fixed: `MARKDOWN`, `docx_text`, `BASE_URL`, `TOKEN` live in `tests/protocol.py` and are imported |
| I12 | Nit | contract | 3.1: `test_mermaid.py` keeps its own copy of the `server` fixture (pre-existing) | fixed: one `server` fixture in `conftest.py` |
| I13 | Nit | contract, scope | R7: module-wide `requires_pandoc` also skips auth tests that need no pandoc | fixed: `requires_pandoc` per test; the refusal tests run without pandoc (15 pass locally) |
| I14 | Nit | contract | D4: `"protocol" in item.keywords` also matches ids; use `get_closest_marker` | fixed: `item.get_closest_marker("protocol")` |
| I15 | Nit | contract | R6: unverified whether plain BM25 already ranks every exact name first, which would make the test blind to a kit regression | accepted: exact-name ranking is the kit's (D3); R6 checks the behavior clients see |
| I16 | Nit | contract, failure, scope | R3: compose doesn't pass `MCP_TOOL_SEARCH_MAX_RESULTS` though README lists it; ARCHITECTURE still says only `httpx.ASGITransport` | fixed: compose passes `MCP_TOOL_SEARCH_MAX_RESULTS`; ARCHITECTURE names both ASGI transports |
| I17 | Nit | failure | R8: partial writes in multi-file upload and store save (pre-existing, unchanged) | accepted: pre-existing and unchanged; the plan's non-goals keep the store and routes as they are |
| I18 | Nit | failure | R8: timeout test relies on pandoc not finishing in 10 ms | accepted: pandoc's startup alone exceeds 10 ms |
| I19 | Nit | failure | R5: `normalized()` drops `meta` and null fields | accepted: R5 names `content`, `structuredContent` and `isError` |
| I20 | Nit | scope | R5: parity runs on memory and HTTP, not stdio | fixed: parity runs on memory, HTTP and stdio |
| I21 | Nit | scope | R4: bootstrap text checked only in memory, not over HTTP or stdio | fixed: `test_protocol.py::test_lists_tools_and_instructions` checks instructions on all 3 transports × 2 modes |
| I22 | Nit | scope | R8: `stdio_env` strips the image's `PANDOC_MCP_PUPPETEER_CONFIG` | fixed: `stdio_env` keeps `PANDOC_MCP_PUPPETEER_CONFIG` |

After the round-1 fixes, same commands (`pandoc-mcp:test` tag): in-image dynamic 108 passed; eager 52 passed, 56 skipped (protocol tests); `ruff check` clean; `uv lock --check` passed. Fix pins: reverting I1 (direct calls) and I3 (`token is None`) made 3 tests fail; I8's test failed before its fix.

## 2026-12-15 · impl-review · phase 01 · round 2 · passed
Diff base: `cbe8023` to `0406296`, working tree clean. Reviewers: contract ✅ · failure ✅ · scope ✅ (the scope reviewer hit a usage limit and was resumed from its transcript). Closed findings I9, I15, I17–I19 passed in the briefs as already decided; none raised again.

| ID | Sev | Lens | Finding | Resolution |
| --- | --- | --- | --- | --- |
| I4 | Nit | contract, failure, scope | Reopened: the stdio test child still loads every other `MCP_*`/`PANDOC_MCP_*` from the repo `.env` (`.env.example` now suggests `MCP_TOOL_DISCOVERY=eager`); the I4 fix pinned only the token | fixed: `stdio_env` sets `PYTHON_DOTENV_DISABLED=1` (python-dotenv's switch), so the child reads no `.env`; not observable in-image, which has no `.env` |
| I23 | Nit | contract | R3: no automated test sets `MCP_TOOL_DISCOVERY=eager` in the environment and sees five tools | fixed: `test_protocol.py::test_eager_from_environment_only` (stdio, env only, five tools) |
| I24 | Nit | contract, scope | R7: the stdio child always gets `PANDOC_MCP_TOKEN=""`, never truly unset | fixed: with dotenv off the stdio child runs with the token truly unset |
| I25 | Nit | contract | R5: README says `call_tool` returns "exactly" what a direct call returns; FastMCP's own failures differ by path | fixed: README says FastMCP's own protocol errors are worded differently on the two paths |
| I26 | Nit | contract | README says eager is "as before v0.4.0 of the kit"; dynamic became the default in kit 0.3.0 | fixed: README says dynamic became the default in kit 0.3.0 |
| I27 | Nit | contract, scope | compose's `${MCP_TOOL_SEARCH_MAX_RESULTS:-5}` repeats the kit's default | accepted: compose can't pass a variable only when set without an extra file; README documents 5 as the kit default |
| I28 | Nit | contract | Tasks 2.1, 2.2, 3.1: three tests overlap on tool names and instructions | accepted: each test comes from its own task and all compare with one constant |
| I29 | Nit | contract | `blob()` helper still duplicated in `test_server.py` and `test_mermaid.py` | fixed: `blob()` lives in `tests/protocol.py` |
| I30 | Nit | contract | Shared test constants split between `conftest.py` and `tests/protocol.py` | fixed: `DISCOVERY_MODES`, `PANDOC_TOOLS`, `DISCOVERY_TOOLS` moved to `tests/protocol.py` |
| I31 | Nit | contract | R4: `BOOTSTRAP_RULES` restates rules from `INSTRUCTIONS`; only the phrase test links them | accepted: R4 requires the restatement; `test_bootstrap_instructions` checks each phrase |
| I32 | Nit | contract | R7: pre-existing `test_http_requires_token` overlaps the new 401 test | accepted: the old test also checks that the removed `/upload` route is 404 |
| I33 | Nit | failure | Task 1.2's Verify text still says `docker build -t pandoc-mcp .` | accepted: task 1.2 is done and its text records what ran then |
| I34 | Nit | failure | The in-image command runs the eager pass only if the dynamic pass passes | accepted: fail-fast; a failed dynamic pass is rerun after its fix |
| I35 | Nit | failure | `ModeClient` assumes an error result's first block is text | accepted: moot after I37, which uses fastmcp's own `Client.call_tool` |
| I36 | Nit | failure | notes.md#in-image-test-command has a garbled sentence | fixed: notes.md#in-image-test-command reworded |
| I37 | Nit | scope | R8: `ModeClient` raises `ToolError` itself, so FastMCP's own `Client.call_tool` error raising is no longer exercised | fixed: `ModeClient.call_tool` uses fastmcp's `Client.call_tool` (`call_tool` proxy in dynamic, direct in eager) |
| I38 | Nit | scope | R8: the transport comparison mixes transport with server config (sandbox on over HTTP only); HTTP sandbox wiring isn't checked end to end | fixed: `test_conversions_match_in_memory` compares HTTP with a memory client on the same server; `test_http_server_runs_pandoc_sandboxed` |
| I39 | Nit | scope | R6: `MCP_TOOL_SEARCH_MAX_RESULTS` from env or CLI isn't shown to reach the server | accepted: the env and CLI mapping is the kit's (D3) |
| I40 | Nit | scope | R7: `--no-auth` tested through config, not the CLI flag or `MCP_AUTH_ENABLED=false` | accepted: the CLI mapping is the kit's (D3) |
| I41 | Nit | scope | R7: 401 checked for POST only, not GET or DELETE on `/mcp` | fixed: `test_http_rejects_missing_and_wrong_tokens` also sends GET and DELETE |
| I42 | Nit | scope | D3/R4: `bootstrap_instructions()` passes `has_detailed=True` instead of `bool(self.instructions)` | fixed: `has_detailed=bool(self.instructions)`; `test_server.py::test_bootstrap_without_detailed_instructions_omits_get_instructions` (failed before the fix) |

After the round-2 fixes: a docx parity case failed once in about 60 runs because the zip's byte count changes when two calls fall in different seconds; `normalized()` now replaces the docx byte count, and 30 looped runs of the docx tests passed. Final runs (README command, `pandoc-mcp:test`): dynamic 112 passed; eager 53 passed, 59 skipped (protocol tests); `ruff check` clean; `uv lock --check` passed; local `uv run pytest` 15 passed, 97 skipped (no pandoc on the host).

## 2026-12-15 · verification · phase 02
Run on branch `feat/3-kit-upgrade-typed-contracts` before the phase 02 review commit (tasks 7.1 and 7.2; D14: no CI, recorded runs). The image was rebuilt first, so its metadata says 0.2.0.

| Check | Command | Result |
| --- | --- | --- |
| In-image suite, dynamic | README's in-image command (`pandoc-mcp:test`, mounts src, tests, examples, scripts, docs) | 193 passed |
| In-image suite, eager | same command, `--tool-discovery eager` | 89 passed, 104 skipped (protocol, contract-client tests: dynamic pass only) |
| Lint | `uv run ruff check` | All checks passed |
| Lock | `uv lock --check` | passed (pandoc-mcp 0.2.0) |
| Contract docs | `uv run scripts/gen_contract_docs.py --check` | up to date |
| Local suite | `uv run pytest` (no pandoc on the host) | 35 passed, 158 skipped |
| Live HTTP, dynamic | container from `pandoc-mcp:test` with a throwaway token; `examples/contract_client.py --url …` | exit 0: text, binary, inline=false and download, get_document, list_assets, error codes, upload flow |
| Live HTTP, eager | same, restarted with `MCP_TOOL_DISCOVERY=eager` in the container's environment only (CMD `pandoc-mcp --mode http`) | exit 0, same checks |
| Live stdio, dynamic and eager | `--stdio-command "docker run -i --rm pandoc-mcp:test pandoc-mcp --mode stdio --tool-discovery <mode>"` | exit 0 both: the common checks plus `needs_http` for upload links |
| R14 log check | after each HTTP run, curl `/upload/<fake>` and `/documents/<fake id>/report.docx` (404 each), then grep `docker logs` | 0 lines with `/upload/`, `/documents/`, the token or the uploaded filename, in both modes |

The live run used `pandoc-mcp:test`, not `pandoc-mcp` (`latest`), so it never replaced the image compose deploys (impl-review I2). Observed, not changed: FastMCP 4.2.10 requests `https://pypi.org/pypi/fastmcp/json` at startup to check for updates.

## 2026-12-15 · impl-review · phase 02 · round 1 · changes-requested
Diff base: `eed0d7d` (phase `base:`) to `4774f00`, working tree clean. Reviewers: contract ✅ · failure ✅ · scope ✅ (reports kept outside the repo until the review ends).

| ID | Sev | Lens | Finding | Resolution |
| --- | --- | --- | --- | --- |
| I43 | Major | contract | D9/R10: no test checks that `get_document.metadata` holds only the stored keys; removing `GetDocumentReply.structured()`'s override would add 10 nulls unnoticed | fixed: `test_server.py::test_metadata_is_exactly_what_was_stored` (upload and conversion; fails without the override) |
| I44 | Major | contract | R12: `create_upload_link`'s `max_files` limit has no code assertion (`limit_exceeded`, `details.limit`) | fixed: `test_upload_link_expires_and_limits` asserts the whole envelope (fails without `details.limit`) |
| I45 | Major | failure | R13/D7: any `TimeoutError`, including an OS ETIMEDOUT naming a store path, maps to `conversion_timeout` with its text | fixed: runner raises `ConversionTimeout`; only it maps to `conversion_timeout`, any other `TimeoutError` is `internal_error`; `test_units.py::test_os_timeout_is_an_internal_error` |
| I46 | Major | failure | R12/D8: `is_file()`/`is_dir()` (and `expanduser()`) run outside the `OSError` guard, so permission errors on the caller's paths become `internal_error`, not `local_path_error`; the root in-image run can't see it | fixed: path checks, `expanduser` and `resolve` inside the guard (`OSError`, `RuntimeError`); `test_units.py::test_local_path_checks_are_guarded` (simulated EACCES, runs as root) |
| I47 | Major | scope | R14/D11: at DEBUG, the runner's `--output …/<filename>` line and the next "as <id>" line together give a download URL | fixed: `runner._loggable` hides the `--output` path; `test_server.py::test_debug_logs_never_pair_an_id_with_its_filename[contents]` |
| I48 | Nit | contract | D3: `run_http_transport` copies the kit's body; the test's `log_level` assertion is always true | fixed: the test compares `log_level` with the effective level (fails if hard-coded) |
| I49 | Nit | contract, scope | R17: codes live in `ERROR_CODES`, the subclasses' `code` and `finish`'s literals; nothing cross-checks them | fixed: `test_units.py::test_every_code_is_documented` (subclass codes, `finish` codes and the kit's equal `ERROR_CODES`) |
| I50 | Nit | contract | R17: the generator's tool→model map isn't compared with the schemas the server advertises | fixed: `test_server.py::test_generated_docs_describe_the_advertised_schemas`; `output_schema()` now inlines `$ref`s as FastMCP sends them (wire and docs unchanged) |
| I51 | Nit | contract | R14: `caplog` can't see `fastmcp.*` records (no propagation); only the live run covers them | accepted: the live `docker logs` check covers FastMCP's own lines |
| I52 | Nit | contract, failure | R14: a purge racing a download makes Starlette's `RuntimeError` (with the stored path) reach uvicorn's error log | accepted: only after the document is purged; the plan's non-goals keep the routes unchanged |
| I53 | Nit | contract, scope | 5.2: stdio `local_path_error` is triggered via `output_path`, not an unreadable `input_path`; the read branch isn't exercised in-image | fixed: with I46, the read branch is tested with a simulated permission error that also runs as root |
| I54 | Nit | contract, scope | R15: the client prints jsonschema's message, which can quote a URL value | fixed: the client prints the failing path and rule, never the value |
| I55 | Nit | contract | R15: the CLI's `--url` path is covered only by the live run | accepted: the live run recorded the `--url` path |
| I56 | Nit | contract | 6.1: the default stdio command breaks if the interpreter path has a space | fixed: `shlex.quote(sys.executable)` |
| I57 | Nit | contract | docs: the error example says 20000000 bytes; the default limit is 20971520 | fixed: docs example uses 20971520 |
| I58 | Nit | contract | R12: `input_path="~nosuchuser/x"` raises `RuntimeError` → `internal_error` | fixed: with I46; `test_units.py::test_unknown_home_is_local_path_error` |
| I59 | Nit | contract, failure | `finish`'s `assert call.result is not None` vanishes under `python -O` | fixed: `finish` raises `RuntimeError` when no result was set |
| I60 | Nit | contract | 1.1: the audit's wire capture isn't recorded anywhere | fixed: recorded below (wire capture matched notes.md#audit) |
| I61 | Nit | contract | Test overlap (`failure()` vs `test_error_codes`, two PDF tests); eager-mode tests don't jsonschema-check list_assets/get_document | accepted: the overlaps test different scopes (suite mode vs pinned modes); the kit validates every success server-side in both modes |
| I62 | Nit | failure, scope | A failed `output_path` write returns an error after the document is stored (no id, orphan); notes.md#audit calls conversion atomic | accepted: pre-existing, stdio-only ordering |
| I63 | Nit | failure | D9: a known metadata key of an unexpected type makes `get_document` fail with `internal_error` | accepted: no writer stores another type; releases only add keys |
| I64 | Nit | failure | `store.save` isn't atomic (pre-existing) | accepted: pre-existing, outside this phase |
| I65 | Nit | failure | On timeout or cancel, xelatex/mmdc children outlive pandoc (pre-existing) | accepted: pre-existing, outside this phase |
| I66 | Nit | failure | R18: `version("pandoc-mcp")` needs an installed package | accepted: D15 reads the installed metadata; the image always installs the package |
| I67 | Nit | failure | R17: the generator's rewrite isn't atomic | accepted: a truncated page fails `--check` loudly; rerunning fixes it |
| I68 | Nit | failure | R15: each HTTP client run holds an upload-link slot for the TTL | accepted: one slot of 100 for the link's TTL |
| I69 | Nit | scope | R14: the INFO conversion line logs an `input_path` verbatim, which could be a stored document's path | fixed: the INFO line logs `input_path` by kind; `test_debug_logs_never_pair_an_id_with_its_filename[input_path]` |
| I70 | Nit | scope | R12: `output_validation_failed` isn't compared direct vs proxied in one mode | fixed: `test_reply_breaking_its_schema` compares direct and proxied in dynamic mode |
| I71 | Nit | scope | R13 vs D7: an uncoded server-side `ValueError` returns `invalid_arguments` with its raw text | accepted: D7 keeps an uncoded `ValueError`'s text as `invalid_arguments` |
| I72 | Nit | scope | docs: the sandbox/local-paths text describes the default, not `PANDOC_MCP_ALLOW_LOCAL_PATHS=true` | fixed: docs explain `PANDOC_MCP_ALLOW_LOCAL_PATHS=true` turns local paths on and the sandbox off |

Task 1.1 capture (I60): each tool's `structuredContent` keys and value types, and its content blocks, captured in both modes over memory and HTTP on phase 01's code, matched notes.md#audit exactly (convert html: text+text; docx: text+resource; `inline=false`: text only; get_document: text+resource with the stored metadata keys; list_assets, create_upload_link, check_upload: text only; failures: `isError` with no structured content), so the table needed no change.

After the round-1 fixes (README command, `pandoc-mcp:test`): dynamic 204 passed; eager 100 passed, 104 skipped; `ruff check` clean; `uv lock --check` passed; `gen_contract_docs.py --check` up to date; local `uv run pytest` 42 passed, 162 skipped. Fix pins: reverting I43, I44, I45, I46, I47, I48, I49, I50 and I69 each made its test fail.

## 2026-12-15 · impl-review · phase 02 · round 2 · changes-requested
Diff base: `eed0d7d` to `5470aec`, working tree clean. Reviewers: contract ✅ · failure ✅ · scope ✅. Closed findings I51, I52, I55, I61–I68, I71 passed in the briefs as already decided. The contract and failure reports were re-typed (save-report can't match a report ending in a file path). Process note: the contract reviewer read an mcp-service-kit checkout outside the repo (read-only) before switching to the repo's `.venv`; it said so in its report.

| ID | Sev | Lens | Finding | Resolution |
| --- | --- | --- | --- | --- |
| I73 | Major | scope | R11/D6: get_document decides text by `TEXT_EXTENSIONS`, which holds `epub`; an EPUB comes back as `inline_content: "text"` with corrupted text, unlike convert_document | fixed: `runner.is_text_document` (the writing format decides, as in convert; the extension only for uploads) and `epub` out of `TEXT_EXTENSIONS`; epub and rtf rows in `test_server.py::test_inline_availability` (fail with the old rule) |
| I74 | Major | scope | R14/D11: at DEBUG, FastMCP's `mcp_operations` logs every `call_tool` with its arguments, so a URL passed as `document` or in `resources` reaches the log | fixed: `server.py` pins `fastmcp.server.mixins.mcp_operations` at INFO; `test_server.py::test_debug_logs_hold_no_call_arguments`; live run at `--log-level DEBUG` with a URL argument: 0 matches |
| I75 | Major | contract | R9: no test checks that every returned key is named in the (open) schema; a key added outside the model would pass every check | fixed: `test_protocol.py::validate` asserts every returned key is a schema property at every depth (fails on a stray key) |
| I76 | Nit | contract | R17: `test_every_code_is_documented` hand-copies `finish`'s codes | fixed: the test reads `finish`'s codes from `results.py`'s source |
| I77 | Nit | contract | R12: the `input_path` oversize `InputTooLarge(limit_bytes)` is untested | fixed: `input_path` oversize row in `_raise_sites` |
| I78 | Nit | contract | R12: "Invalid metadata key", "reference_doc only applies" and "Cannot tell the input format" aren't in the raise-site table | fixed: input-format, `reference_doc` and metadata-key rows in `_raise_sites` |
| I79 | Nit | contract, scope | D5: `_open` reimplements FastMCP's `dereference_refs` without its cycle guard | fixed: `output_schema()` uses FastMCP's `dereference_refs` (docs unchanged) |
| I80 | Nit | contract | notes.md D5/D7/D8 text still says `$defs` are advertised and any `TimeoutError` maps to `conversion_timeout`; no decision-log entry | fixed: notes.md#d5, #d7, #d8 and a decision-log line in plan.md |
| I81 | Nit | contract, failure | R14: an `OSError` from `store_upload` in the upload route (ENOSPC, EACCES, EMFILE) reaches uvicorn's error log with `<id>/<filename>`; a new trigger beyond I52 | fixed: the upload route catches `OSError`, logs the class only and answers 500; `test_server.py::test_upload_store_failure_keeps_the_path_out` (the download side stays accepted as I52) |
| I82 | Nit | contract | R14: the upload-log test doesn't check the line holds the id and size | fixed: the upload-log test checks the id and size |
| I83 | Nit | contract, failure, scope | R15: the client skips validation silently when a tool advertises no `outputSchema`, then fails on a `KeyError` against an old server | fixed: the client raises `ContractError` for a tool with no `outputSchema`; `test_contract_client.py::test_a_tool_without_a_schema_is_a_contract_failure` |
| I84 | Nit | contract, failure | R17: `ERROR_CODES` texts and the retry guidance are incomplete (`invalid_arguments` triggers; `limit_exceeded` for open links is transient; `unknown_upload` after a restart; codes that can follow a stored document) | fixed: `ERROR_CODES` texts and the docs' retry guidance (regenerated) |
| I85 | Nit | contract | 2.2: five existing tests were rewritten for codes; the `max_files` case no longer checks that `Client.call_tool` raises | fixed: the `max_files` case checks `Client.call_tool` raises `ToolError` again; the other four rewrites keep their message checks in `failure()` |
| I86 | Nit | contract | 6.1: the client's recipe and `tests/protocol.py` both implement discovery and calls | accepted: the example client must stand alone |
| I87 | Nit | failure | D7: cancellation is tested only on a bare `tool_errors`; no test cancels a running conversion | fixed: `test_units.py::test_cancelling_a_running_conversion_cancels_the_call` (fails if `tool_errors` caught `BaseException`) |
| I88 | Nit | failure | R12: two stdio processes sharing the default relative store can race a purge into `internal_error` | accepted: needs two stdio processes sharing one store |
| I89 | Nit | scope | R17: the hand-written limits in docs/tool-contracts.md aren't checked | accepted: R17 covers the generated tables only |

After the round-2 fixes (README command, image rebuilt): dynamic 210 passed; eager 105 passed, 105 skipped; `ruff check` clean; `uv lock --check` passed; `gen_contract_docs.py --check` up to date; local `uv run pytest` 43 passed, 167 skipped. Fix pins: reverting I73, I74, I75, I81, I83 and I87 each made its test fail. Live run at `--log-level DEBUG` (`pandoc-mcp:test`, throwaway token): the example client exited 0 and a `get_document` by URL succeeded; of 70 log lines (24 DEBUG), none held `/documents/`, `/upload/`, the uploaded filename, the token or FastMCP's "Handler called" line. No Blocker or Major is open, so the review passes after round 2 with no third round.

## 2026-12-15 · history rewrite · branch `feat/3-kit-upgrade-typed-contracts`
At the owner's request, the `Co-Authored-By` trailer was removed from every commit message on the branch (`git filter-branch --msg-filter`; file trees unchanged), so the commits have new hashes. Earlier entries and the reports keep the old hashes; this maps them. Phase 02's `base:` was updated to the new hash.

| Old | New | Commit |
| --- | --- | --- |
| `c28847f` | `fc84f8d` | Upgrade to mcp-service-kit v0.4.0 with dynamic tool discovery (#2) |
| `0406296` | `0ac2c73` | Address phase 01 impl-review round 1 |
| `bdffa5c` | `fcf44c5` | Address phase 01 impl-review round 2 |
| `eed0d7d` | `c11379a` | Mark plan phase 01 done (phase 02's base) |
| `7aca2b9` | `6717024` | Typed tool contracts: reply models, coded errors, quiet logs (#1) |
| `4774f00` | `73c8f0b` | Contract client, generated contract docs and v0.2.0 (#1) |
| `5470aec` | `27162e3` | Address phase 02 impl-review round 1 |
| `2613c6b` | `f84fe94` | Address phase 02 impl-review round 2 |
| `e93680a` | `a26a15f` | Mark plan phase 02 done; plan implemented |

## 2026-12-15 · ADR review
ADRs in force reviewed: none (the repository had no ADR directory; `docs/adrs/` was created).
ADRs created, each confirmed by the owner:
- [ADR-0001](../../adrs/0001-typed-tool-contracts.md): every tool has a typed, additive contract (D5–D9, D13).
- [ADR-0002](../../adrs/0002-no-capability-urls-in-logs.md): capability URLs never reach the logs (D11, I47, I74).
- [ADR-0003](../../adrs/0003-json-ast-as-is.md): Pandoc's JSON AST is returned as-is; no knowledge schema here (D10).
Not recorded as ADRs (tactical): D1, D2, D3, D4, D12, D14, D15.
