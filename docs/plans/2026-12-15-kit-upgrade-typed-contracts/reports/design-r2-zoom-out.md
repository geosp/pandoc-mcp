## Review: Kit v0.4.0 upgrade and typed tool contracts (plan at cbe8023)

**Overall:** I found no Blockers and five Majors.
- **Root cause (lens 1):** the plan fixes the causes. The missing `outputSchema` is fixed by reply models, text-only errors by the code set, and the access log printing capability URLs by switching that log off.
- **Placement (lens 3):** fits the code. `tool_errors`/`finish` stay in `results.py`, the MCP-free `errors.py` sits next to the business modules that raise its errors, and `examples/` and `scripts/` follow the reference providers.
- **Simplicity (lens 2):** nothing is built for an unstated future need.
- **Where the problems are:** a test that can't pass as specified, a rollback that isn't safe, and how failures are handled.

**Scope limit:** I could only read kit 0.1.0, in `.venv`. Statements about kit 0.4.0 are inferred from 0.1.0's patterns.

**Earlier review rounds:** `reviews.md` records only design round 1. The round-2 reports (`reports/design-r2-*.md`) were written after the plan's last edit, and several of their findings are still in the plan text. I re-checked them against the code, and I repeat below only the ones that still hold.

### Major

**M1. R5 and phase 01 task 3.2: the parity test can't pass as written.**
- **Where:** `Requirements › R5` ("the two results are equal") and phase 01 task 3.2 ("`content`, `structuredContent` and `isError` are equal in every case").
- **Problem:** a direct call and a proxied call each run the tool once, so they create different ids, URLs and tokens:
  - every save mints a new id: `doc_id = uuid.uuid4().hex` (src/pandoc_mcp/documents.py:60);
  - the id and URL appear in the summary text (features/convert_document/tool.py:129-130) and in `structuredContent` (results.py:170-172);
  - `create_upload_link` mints a new token and `upload_id` on every call (uploads.py:49-56);
  - two DOCX blobs probably also differ in their zip timestamps.
- **Fix:** state which fields are normalized before comparing (id, url, upload_url, upload_id, the id and URL inside `content[0]`, the blob), or compare decoded `word/document.xml`.

**M2. Rollout steps 3 and 5, phase 01 task 4.1, phase 02 task 7.2: nothing proves that `MCP_TOOL_DISCOVERY=eager` from the environment reaches the server.**
- **Why it matters:** setting eager mode in `.env` is the only lever for both the migration and the first rollback option.
- **The hazard:** the kit writes CLI values into the environment, and in 0.1.0 it does so unconditionally for flags that have a default: `os.environ["MCP_TRANSPORT"] = args.mode` (.venv/.../mcp_service_kit/server.py, `apply_cli_args_to_environment`). The Dockerfile already warns about exactly this: "--mode is required: the CLI default (stdio) overrides MCP_TRANSPORT" (Dockerfile:50).
- **What could go wrong:** if 0.4.0's `--tool-discovery` flag has a non-None default that is applied the same way, then `CMD ["pandoc-mcp","--mode","http"]` forces dynamic mode, and eager in `.env` silently does nothing.
- **What the plan tests instead:**
  - The spike's eager run was the in-process pytest suite (notes.md "Spike"), not the CLI path.
  - The stdio tests always pass the flag explicitly (notes.md#d4).
  - Task 4.1 checks only `docker compose config`.
  - Task 7.2 says "after a restart, in eager mode" without saying how eager is set.
- **Fix:** in 7.2, set eager through `.env`/compose only (no CLI flag) and assert that `tools/list` shows the five tools.

**M3. Rollout steps 2 and 5: the rollback target isn't safe to retag, and step 5 doesn't say how to start it.**
- **Where:** step 2 ("`docker tag pandoc-mcp:latest pandoc-mcp:0.1.0`") and step 5 ("start `pandoc-mcp:0.1.0` from step 2").
- **Repeating step 2 is unsafe:** if an operator repeats the procedure after a first attempt that already rebuilt `latest`, step 2 retags the 0.2.0 image as `0.1.0`. The real 0.1.0 image becomes dangling and can be pruned.
- **`latest` may not be the running image:** the operator may have rebuilt `latest` without restarting. The safe source is the running container's image id: `docker tag $(docker inspect -f '{{.Image}}' <container>) pandoc-mcp:0.1.0`. Also skip the tag if `pandoc-mcp:0.1.0` already exists.
- **Step 5 is incomplete for compose:** compose runs `image: pandoc-mcp:latest` with `build: .` (docker-compose.yml:3-4), so `docker compose up` won't start `0.1.0`. Rollback needs an explicit step, such as `docker tag pandoc-mcp:0.1.0 pandoc-mcp:latest && docker compose up -d --no-build`, or an image override.

**M4. D11, R14 and notes.md#d7 "Logging": an `internal_error` will leave nothing to debug from.**
- **The plan:** `internal_error` is logged as "`tool <name> failed (<ExceptionClass>)`, with no message and no traceback."
- **What is lost:** today FastMCP logs these with `exc_info` (.venv/.../fastmcp/server/server.py:1546-1548). After the change, a real server bug in production leaves only the exception class, with no file or line. `internal_error` is exactly the path where diagnostics are needed.
- **Fix:** R14's concern is the exception *message*, which can hold `<id>/<filename>`. Logging the stack frames without the message (`traceback.format_tb(e.__traceback__)`) keeps file, line and code and adds no data values. Alternatively, log the full `exc_info` at DEBUG only.

**M5. notes.md#d8 and #d7: failures on caller-supplied local paths become a server `internal_error`, and their message is lost.**
- **The code paths (stdio):**
  - `Path(input_path).resolve()` and `path.read_bytes()` (src/pandoc_mcp/pandoc_service.py:272-278);
  - `mkdir` and `write_bytes` on `output_path` (pandoc_service.py:290-294).
- **What happens:** these can raise `PermissionError`, `IsADirectoryError` or `NotADirectoryError`. Today the caller gets "Error calling tool 'convert_document': [Errno 13] Permission denied: '/…'" (fastmcp server.py:1562; masking is off by default).
- **Under D7:** they map to "any other Exception → `internal_error`" with text "convert_document failed (PermissionError)".
- **Why that's wrong:**
  - The code tells a no-LLM client "server bug" when the caller made a mistake.
  - The message no longer says which path failed.
  - The paths are the caller's own, so hiding them protects nothing.
  - It contradicts R12's "Every failure the server anticipates" and D8's claim that its inventory is complete.
- **Fix:** have `_read_input`/`_write_local` catch `OSError` and raise a coded `ToolProblem` with today's text, for example under `input_file_not_found` or a new `local_path_error`.

### Nits

- **plan.md › R8 scenario 2:** it asks for "an upload-link flow and a download" over stdio as well. Upload links exist only over HTTP (service.py:69-71), and task 3.5 already limits this to HTTP. Still open from round 2.
- **Phase 02 task 5.5:** it says "as proxied calls in both modes". Eager mode has no proxied call: notes.md#d4's `call()` goes direct in eager mode.
- **plan.md › Risks, bullet 2:** it says a drifted reply "fails as `output_validation_failed`". Under D5 and D7, a drift raises pydantic `ValidationError` while the model is built, which maps to `internal_error`. Only task 5.3's monkeypatch reaches the kit's validator.
- **notes.md#d7, `TimeoutError` row:** `details.timeout_s` has no source. runner.py:158 raises a plain `TimeoutError` that carries only text, and `finish(call, tool)` has no config.
- **notes.md#d7 mapping table:** it has no `ToolError` row, so any `ToolError` left in a tool body becomes `internal_error`. Today they are raised at check_upload/tool.py:37 and create_upload_link/tool.py:31, 35 and 39, and task 3.1 must convert every one.
- **Phase 01 task 2.1:** `test_tools_and_instructions` also asserts `"contents_base64" in client.instructions` (tests/test_server.py:52). That fails in dynamic mode once task 2.2's short bootstrap text replaces the full instructions.
- **Phase 01 task 3.4:** it never checks R7's "logs the kit's warning" under `--no-auth`. A `caplog` assertion would cover it.
- **plan.md › R5 "for every tool … failures":** FastMCP's own failures differ between a direct and a proxied call. The proxied text names `call_tool` ("Error calling tool 'call_tool': Unknown tool…", notes.md:42-43). R5 should be scoped to failures the tool raises itself.
- **Phase 01 task 3.6 and phase 02 task 5.2:** a "1-second timeout with a slow filter or input" is a flaky fixture. Setting `server.service.pandoc.runner.timeout_s` to something like 0.01 is deterministic, since `runner.timeout_s` is read on each `run` (runner.py:153).
- **Phase 02 task 6.2:** it only links ARCHITECTURE.md, whose "Extending" section ("wrap calls in `tool_errors()`", docs/ARCHITECTURE.md:202-204) and the line describing `results.py` as "ToolError mapping" (:52) go stale after task 3.2. Add a task to update both.
- **plan.md › Rollout step 3:** it doesn't warn that the restart drops all open upload links, which live only in memory (uploads.py:46-47), and kills any conversion in flight. The restart should be scheduled when the server is idle.
- **Phase 02 task 5.3:** it doesn't assert that the kit's `output_validation_failed` path keeps the payload out of the logs. That payload holds `url`, which is `<id>/<filename>`, so R14 is unchecked on that path.
- **notes.md#d5 "`extra="forbid"`" vs D8 and the tool-contracts.md "versioning (additive-only)" section:** with `additionalProperties: false`, every added reply key breaks any consumer that validates against a cached schema. The versioning docs should say that clients must re-fetch the schema.

### Files
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/plan.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/phases/01-kit-upgrade.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/phases/02-typed-contracts.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/notes.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/reviews.md
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/documents.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/pandoc_service.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/results.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/runner.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/uploads.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/service.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/features/convert_document/tool.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/features/check_upload/tool.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/features/create_upload_link/tool.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_server.py
- /home/geo/develop/projects/pandoc-mcp/docs/ARCHITECTURE.md
- /home/geo/develop/projects/pandoc-mcp/Dockerfile
- /home/geo/develop/projects/pandoc-mcp/docker-compose.yml
- /home/geo/develop/projects/pandoc-mcp/.venv/lib/python3.13/site-packages/mcp_service_kit/server.py (kit 0.1.0)
- /home/geo/develop/projects/pandoc-mcp/.venv/lib/python3.13/site-packages/fastmcp/server/server.py
