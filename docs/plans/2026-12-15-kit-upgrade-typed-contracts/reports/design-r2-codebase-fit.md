## Review of the plan at /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts against the code at `cbe8023`

**Overall:** No Blockers. The plan fits the code: every file, function, raise site, log line and config key the plan names exists and does what it says. The problems are in scenarios that can't pass as written, one rollout lever that nothing proves works, and docs that will go stale.

**Scope:** I stayed inside the repo, as asked. That means I could not read the kit at v0.4.0 (bootstrap and discovery hooks, the `--tool-discovery` CLI flag, its validator). For those I relied on notes.md and reports/design-r1-codebase-fit.md, and I flag below the one place where that matters.

**Claims I confirmed:**
- **Log lines:** service.py:162, pandoc_service.py:197 and runner.py:144 log what the plan says.
- **Cancellation:** runner.py:159-161 re-raises `CancelledError`.
- **D8 raise sites:** every site in `assets.py`, `pandoc_service.py`, `runner.py`, `uploads.py` and the two upload tools is in the table. No site is missing.
- **D9 metadata keys:** the 14 keys match documents.py:65 and pandoc_service.py:189-207.
- **Lock and versions:**
  - uv.lock:740 pins the kit at `v0.1.0#1c9a7b1` and fastmcp at 4.1.3.
  - `service_version` is hard-coded at server.py:70.
  - `validate_configuration` raises `ValueError` (server.py:80-87).
- **Inline rules:** results.py:57-66 matches the audit.
- **Error text on the client:** FastMCP's client raises `ToolError` with the text of `content[0]` for any `isError` result (.venv/.../fastmcp/client/mixins/tools.py:369-374), so R12's second scenario holds.
- **Task counts:** 13 tasks in phase 01 and 17 in phase 02, as the plan's table says.

### Major

**M1. R5 and phase 01 task 3.2: "the two results are equal" can't hold for `convert_document` or `create_upload_link`.**
- **The problem:** each call stores a new document under a new id, and the reply puts that id in its text and its URL.
  - documents.py:60 assigns `doc_id = uuid.uuid4().hex` on every save.
  - convert_document/tool.py:129-130 puts the id and URL into `content[0]`.
  - results.py:71-72 puts them into `structuredContent`.
- **Upload links:** `create_upload_link` mints a new token and `upload_id` on every call (uploads.py:53-54).
- **DOCX blobs:** a direct and a proxied DOCX conversion probably also differ in their zip and core.xml timestamps, unless `SOURCE_DATE_EPOCH` is set.
- **Where:** R5 says "the two results are equal"; task 3.2's verify says "`content`, `structuredContent` and `isError` are equal in every case".
- **Fix:** say which fields are normalized before comparing (id, url, upload_url, upload_id, the id and URL in the summary text, and the blob, or compare decoded `word/document.xml`), or pin those values.

**M2. Phase 01 task 4.1 and Rollout steps 3 and 5: nothing checks that `MCP_TOOL_DISCOVERY=eager` in `.env` or compose actually reaches the server.**
- **Why it matters:** setting eager mode in `.env` is the only lever for both the migration and the rollback.
- **How the kit's CLI can override it:** the kit writes CLI values into the environment. In 0.1.0, `--mode` always overwrites `MCP_TRANSPORT` with its default (.venv/.../mcp_service_kit/server.py:381-400). The Dockerfile's last line notes "--mode is required: the CLI default (stdio) overrides MCP_TRANSPORT".
- **The risk:** if v0.4.0's `--tool-discovery` flag has a non-None default that is applied the same way, `CMD ["pandoc-mcp","--mode","http"]` would force dynamic mode, and the eager setting would silently do nothing.
- **What the plan checks instead:** task 4.1 verifies only `docker compose config`. Phase 02 task 7.2 restarts "in eager mode" without saying how eager is set.
- **Fix:** in 4.1 or 7.2, start the container with `MCP_TOOL_DISCOVERY=eager` set through the environment (no CLI flag) and assert that `tools/list` shows the five tools.

**M3. Phase 02 has no task to update `docs/ARCHITECTURE.md`, so its rules for adding a tool go stale.**
- **What goes stale:**
  - The "Extending" section says to "wrap calls in `tool_errors()`" (ARCHITECTURE.md:202-204).
  - The module table and diagram describe `results.py` as "ToolError mapping" (ARCHITECTURE.md:52, 78).
  - Neither lists `replies.py` or `errors.py`.
- **What phase 02 changes:** after task 3.2, `tool_errors` takes the tool name and pairs with `finish()`, and every tool also needs `output_schema=`. A new tool written from the current text would ship with no schema and no codes.
- **What the plan covers:** phase 01 task 4.1 edits "code-layers" before those modules exist. Phase 02 task 6.2 only adds a link.
- **Plan text:** Assumptions says "the layers in ARCHITECTURE.md stay as they are", which holds for the layers but not for the module table or the Extending section.
- **Fix:** add a task in phase 02 to update both.

### Nits

- **Plan:** R8, scenario 2. **What:** it asks for "an upload-link flow and a download" over stdio, "same result as in-memory". **Why:** upload links exist only over HTTP (service.py:69-71), and the in-memory test server is stdio. Task 3.5 already limits this to HTTP; R8 should say so too (round 2 also raised this, and it is still open).
- **Phase 02:** task 5.5, "as proxied calls in both modes". **What:** proxied calls only exist in dynamic mode. **Why:** in eager mode the `call()` helper calls directly (notes.md#d4).
- **Plan:** Risks, bullet 2. **What:** it says a drifted reply "fails as `output_validation_failed`". **Why:** under D5 and D7, a drift raises pydantic `ValidationError` while the model is built, and D7's table maps that to `internal_error`. Only the monkeypatched dump in task 5.3 reaches the kit's code.
- **notes.md#d7:** `TimeoutError` row. **What:** `details.timeout_s` has no source inside `finish()`. **Why:** runner.py:158 raises a plain `TimeoutError` carrying only text, and `finish(call, tool)` has no config. Say whether the runner attaches the value or the tool passes it in.
- **notes.md#d7:** mapping table. **What:** there is no row for a raised `ToolError`, so one left in a tool body becomes `internal_error`. **Why:** check_upload/tool.py:37 and create_upload_link/tool.py:31,35,39 raise `ToolError` today, and task 3.1 must convert all of them.
- **Phase 01:** task 2.1. **What:** it keeps `test_tools_and_instructions`, which also asserts `"contents_base64" in client.instructions` (tests/test_server.py:52). **Why:** that fails in dynamic mode once task 2.2 adds the short bootstrap text, unless the text contains that word. The spike never got that far, because the tool-list assertion failed first.
- **Phase 01:** task 3.4. **What:** it doesn't check R7's "logs the kit's warning" under `--no-auth`. **Why:** R7 states it as a requirement; a `caplog` check would cover it.
- **Plan:** D3, "Only `bootstrap_instructions()` and `run_http_transport()` are overridden". **What:** server.py:60-87 already overrides six members, and D15 changes `service_version`. **Why:** the plan should say "newly overridden".
- **Phase 02:** tasks 6.1 and 7.2. **What:** the client's CLI has `--url`/`--token` or "stdio by default", with no option for the command to spawn. **Why:** the live stdio run needs `docker run -i --rm <image> pandoc-mcp --mode stdio [--tool-discovery …]`. The image has no ENTRYPOINT (Dockerfile CMD), so the command must come after the image name, which "docker run -i … pandoc-mcp --mode stdio" leaves unclear.

### Files
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/plan.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/phases/01-kit-upgrade.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/phases/02-typed-contracts.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/notes.md
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/documents.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/results.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/runner.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/service.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/server.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/uploads.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/features/convert_document/tool.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/features/check_upload/tool.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/features/create_upload_link/tool.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_server.py
- /home/geo/develop/projects/pandoc-mcp/docs/ARCHITECTURE.md
- /home/geo/develop/projects/pandoc-mcp/Dockerfile
- /home/geo/develop/projects/pandoc-mcp/.venv/lib/python3.13/site-packages/mcp_service_kit/server.py (kit 0.1.0)
- /home/geo/develop/projects/pandoc-mcp/.venv/lib/python3.13/site-packages/fastmcp/client/mixins/tools.py
