## Review: Kit v0.4.0 upgrade and typed tool contracts

I found three Majors and five Nits, and no Blockers.

The plan fixes the causes named under Why. It adds an advertised `outputSchema`, coded envelopes and explicit inline fields, and it turns off the access log, which is the actual source of the capability URLs seen in notes.md#r14. Placement is right: `replies.py` and `errors.py` sit next to `results.py`, and `run_http_transport` and `bootstrap_instructions` are kit hooks. I could not check any v0.4.0 kit claims. Only kit 0.1.0 and fastmcp 4.1.3 are in `/home/geo/develop/projects/pandoc-mcp/.venv`, and searching outside the repo was blocked, so I took the spike and probe results in notes.md as given.

### Major

**M1. The in-image suite can't see the new phase 02 files, and step 7.1 runs on a stale image.**
- Where: `phases/02-typed-contracts.md` tasks 6.1, 6.2, 6.3 and 7.1; `phases/01-kit-upgrade.md` task 4.1.
- What is wrong: the in-image command mounts only `tests/` (README.md:219-220, docs/ARCHITECTURE.md:218-219) or `tests/` and `src/` (notes.md Baseline). The Dockerfile copies only `pyproject.toml uv.lock README.md`, `src` and `assets` (Dockerfile lines `COPY pyproject.toml uv.lock README.md ./`, `COPY src ./src`, `COPY assets ./assets`).
  - Task 6.1 says the client is run "in-image" (`tests/test_contract_client.py` runs `examples/contract_client.py`). Task 6.2's drift test runs `scripts/gen_contract_docs.py --check` against `docs/tool-contracts.md`. None of `examples/`, `scripts/` or `docs/` exists inside the container.
  - The project is installed editable (uv.lock:815 `source = { editable = "." }`), so its version metadata comes from the `pyproject.toml` baked into the image. Task 6.3's test `serverInfo.version == "0.2.0"` reads `importlib.metadata.version`, so it fails in-image until the image is rebuilt after the bump.
  - Task 7.1 runs "the in-image suite in both modes" before task 7.2 says "rebuild the image".
- Fix:
  - Phase 01 task 4.1 should document an in-image command that also mounts `examples/`, `scripts/` and `docs/`.
  - Phase 02 task 7.1 should rebuild the image first.
  - Alternatively, say which of these tests run only on the host.

**M2. "Rollout & rollback" step 4 can't be carried out as written, and the deploy order isn't stated.**
- Where: `plan.md` › Rollout & rollback, steps 2-4.
- What is wrong:
  - **No previous image to go back to:** step 4 says "redeploy the previous image". The image is only ever `pandoc-mcp:latest` (docker-compose.yml `image: pandoc-mcp:latest`), and notes.md Baseline says "no git tags, no GitHub releases". Step 2's rebuild overwrites the only previous image. The plan needs a step before the rebuild that tags the current image (e.g. `docker tag pandoc-mcp:latest pandoc-mcp:0.1.0`), or a rollback that rebuilds from `cbe8023`.
  - **Wrong actor for eager mode:** step 3 has "Consumers … or set `MCP_TOOL_DISCOVERY=eager`". That variable is set by the server operator, not by consumers. The plan doesn't say whether the deployed `.env` gets eager mode before step 2's rebuild. Without it, any program that reads `tools/list` breaks between steps 2 and 3, which is the plan's own Main risk.
  - **Rollback order:** the plan doesn't say that rolling back to 0.1.0 after mx-knowledge#9 starts depending on `error.code` or `outputSchema` breaks that consumer. The consumer has to roll back first, or the server stays on v0.2.0 in eager mode.

**M3. D7 / phase 02 task 3.2: `tool_errors` can't "return" a `ToolResult` in its current form, and what it wraps doesn't cover R13.**
- Where: `plan.md` › Decisions › D7; `phases/02-typed-contracts.md` tasks 2.2 and 3.2.
- What is wrong:
  - `tool_errors` is a `@contextmanager` used as `with tool_errors():` (results.py:29-41). A `with` block can't make the enclosing tool return a value, yet D7 says it "*returns* the error `ToolResult`".
  - The block wraps only the service call: convert_document `with tool_errors(): result = await pandoc.convert(...)`, and get_document `pandoc.get_document(document)`. `document_result`, the summary building, `list_assets` and `check_upload` all run outside any handler today. So "a tool body that raises `OSError`" (R13) is caught only if the new mechanism wraps the whole function.
  - The existing `test_conversion_error_hints` (tests/test_units.py:77-86) asserts `pytest.raises(ToolError)` around `with tool_errors()`. It must change, but task 2.2 says "the existing tests pass unchanged", and no task lists this test.
- Fix: state the mechanism. That is probably a decorator applied under `@mcp.tool`, using `functools.wraps` so FastMCP still builds the input schema from the real signature, and catching `Exception` rather than `BaseException`, so that `CancelledError` still reaches runner.py:159-161, which kills pandoc. Also list the updated unit test.

### Nits

- **N1.** `plan.md` › D11 / phase 02 task 4.1: the override repeats the kit's `run_http_transport` body. In kit 0.1.0 that passes `transport`, `host`, `port` and `log_level` (mcp_service_kit/server.py:240-255), but task 4.1's verify checks only `access_log: False`. It should assert the full set of kwargs the v0.4.0 kit passes. Separately, R14 doesn't hold when the app is served through `create_asgi_app()` under an external uvicorn (the kit's docstring at server.py:221 invites that), so the docs should say so.
- **N2.** `notes.md` › D8 / phase 02 task 3.2: the plan doesn't say what an uncoded `ValueError` maps to. Today every `ValueError` reaches the client with its message (results.py:34-35). Under the new rule, "anything else → `internal_error`", something like the `UnicodeEncodeError` from `contents.encode("utf-8")` at pandoc_service.py:253 becomes `internal_error` with its message hidden. That is a change from today, so the plan should state it.
- **N3.** `plan.md` › D4 vs phase 01 tasks 3.1-3.4 and phase 02 task 5.1: D4 says the pytest option sets every server's mode and the suite runs once per mode. But `connect(transport, mode)` and "3 transports × 2 modes" read as if mode is a parameter. If it is both, those tests run four times. The parity tests (phase 01 task 3.2, "in dynamic mode") also have to force dynamic mode when the option is `eager`.
- **N4.** `plan.md` › Decisions: nothing records why the kit's dynamic default (the BREAKING change and Main risk) is accepted instead of pinning pandoc's default to eager, which is a one-line setting. If #2 requires it, cite #2 in a decision.
- **N5.** `notes.md` › D5 / `plan.md` › D9: the "optional typed" `DocumentMetadata` keys must allow `null` as well as being absent. Uploads store `"format": guessed`, which is `None` for unknown extensions (pandoc_service.py:205-206). A plain `format: str` would then fail `get_document` on existing stored uploads with `output_validation_failed`.

### Files referenced
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/plan.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/phases/01-kit-upgrade.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/phases/02-typed-contracts.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/notes.md
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/results.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/pandoc_service.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/features/convert_document/tool.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/features/get_document/tool.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_units.py
- /home/geo/develop/projects/pandoc-mcp/Dockerfile
- /home/geo/develop/projects/pandoc-mcp/docker-compose.yml
- /home/geo/develop/projects/pandoc-mcp/README.md
- /home/geo/develop/projects/pandoc-mcp/docs/ARCHITECTURE.md
- /home/geo/develop/projects/pandoc-mcp/uv.lock
