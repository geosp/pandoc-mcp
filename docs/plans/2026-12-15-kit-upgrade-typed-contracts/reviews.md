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
