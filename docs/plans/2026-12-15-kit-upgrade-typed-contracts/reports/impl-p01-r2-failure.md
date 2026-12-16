## Phase 01 impl-review: failure lens (diff `cbe8023..HEAD`, at `0406296`)

**No Blockers or Majors.** Phase 01 adds no persisted state. The only production change is `PandocMCPServer.bootstrap_instructions()` in `/home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/server.py:92-96`, and it is pure: it builds a string on the kit's own `discovery.bootstrap_instructions` (kit `discovery.py:94-126`). I found four Nits, listed at the end.

### Units walked and what happens at each failure point

**1. Server startup: `main()` then `run()`**
- Order: `load_dotenv()`, then CLI arguments are applied to the environment, then the config and service are built (kit `server.py:575-583`). After that, `run()` calls `validate_configuration()`, then `service.initialize()` (pandoc probe, `ensure_directory`), then `create_mcp_app()` (auth provider and the discovery lifespan), then the transport (kit `server.py:360-380`).
- Failure before any state is saved: an HTTP start with an empty or unset token raises in `validate_configuration` (`server.py:102-109`) before `initialize`, so nothing is created. The kit turns the `ValueError` into `sys.exit(1)` (kit `server.py:373-375`).
- Restart: upload links are in memory and are lost on restart. That is pre-existing and documented in Rollout step 3.
- Cancellation: nothing in the new `call_tool` proxy catches `CancelledError`. The kit's validator only wraps `call_next` (kit `validation.py:140-151`; its `except Exception` at :185 covers schema checking only). So `runner.py:157-159` still kills pandoc on cancel.
- An invalid `MCP_TOOL_DISCOVERY` or `MCP_TOOL_SEARCH_MAX_RESULTS` in compose fails closed when the config is built (kit `config.py:116-137`). With `restart: unless-stopped` that becomes a loud restart loop, which is acceptable.

**2. Test harness `connect()`** (`/home/geo/develop/projects/pandoc-mcp/tests/protocol.py:300-333`)
- It enters the lifespan first, then the HTTP client, then the MCP `Client`, and an `AsyncExitStack` unwinds them in reverse.
- If the lifespan's collision check raises (kit `discovery.py:162-186`), no client is ever opened.
- Over stdio, `keep_alive=False` means the subprocess is torn down when the client exits.
- `make_server` and `connect` change `app_config` in place: transport, auth, token and mode. Every later `make_server` call resets transport, auth and token, so the http → memory sequence in `test_conversions_match_in_memory` (`test_protocol.py:586-606`) starts clean. The shared `output_dir` only gains new uuid ids, so earlier runs cannot collide with later ones.

**3. In-image test command** (README, ARCHITECTURE, notes.md#in-image-test-command)
- The container runs with `--rm`, so a partial `uv sync` (for example after a network drop) leaves nothing behind.
- The two passes are joined by `&&` (see Nit 3).

**4. Rollout steps 2–5**
- Step 2 tags the running container's image id (`docker inspect -f '{{.Image}}'`), and is skipped when `pandoc-mcp:0.1.0` already exists. A rerun after a partial rollout therefore cannot re-tag a new build as 0.1.0.
- Compose now passes `MCP_TOOL_DISCOVERY` and `MCP_TOOL_SEARCH_MAX_RESULTS` (`docker-compose.yml:9-10`). The 0.1.0 image ignores them because pydantic-settings reads only declared fields, so rolling back is safe.

### Nits

1. **`tests/protocol.py:285-297` (`stdio_env`), D4/R3: the stdio test child still takes `MCP_*` and `PANDOC_MCP_*` values from the repo `.env`.** The new evidence beyond I4 is below.
   - How it happens: `stdio_env` strips `MCP_*` and `PANDOC_MCP_*`, then sets back only the token, the directories, the base URL and the puppeteer config. The kit's `main()` then calls `load_dotenv()` (kit `server.py:577`). `find_dotenv` walks up from the kit's file in the repo's `.venv` (dotenv `main.py:366-379`), so it finds `/home/geo/develop/projects/pandoc-mcp/.env`. It refills every variable that was stripped and not set back.
   - Scenario: Rollout step 3 tells the operator to put `MCP_TOOL_DISCOVERY=eager` in exactly that `.env`. A local run with pandoc installed would then fail the I5 test `test_stdio_without_flag_uses_dynamic` (`test_protocol.py:432-436`): the child reads eager and lists the five tools. A `.env` holding `PANDOC_MCP_MAX_INLINE_BYTES` or `PANDOC_MCP_TIMEOUT_S` would likewise make the stdio side of `test_conversions_match_in_memory` differ from memory.
   - Exposing test: put `MCP_TOOL_DISCOVERY=eager` in `.env` and run `test_stdio_without_flag_uses_dynamic` with pandoc on PATH.
   - Fix: add `env["PYTHON_DOTENV_DISABLED"] = "1"`; `_load_dotenv_disabled` is at dotenv `main.py:22-29`. That would also make the empty-token workaround unnecessary.
   - Why only a Nit: the recorded runs are in-image, where `.dockerignore` keeps `.env` out and the command doesn't mount it, and the dev machine has no pandoc (notes.md#baseline). Today the leak is reachable only on a host that has pandoc and a `.env`.
2. **`docs/plans/.../phases/01-kit-upgrade.md` task 1.2 Verify, Rollout/I2: the text still says `docker build -t pandoc-mcp .`.** That rebuilds `pandoc-mcp:latest`, the tag compose deploys, which I2 moved the test command away from. Run on a deploy host, a later `docker compose up -d` (after a reboot, say) would recreate the service from the unreleased build. Step 2 tags by image id, so the rollback tag itself stays safe. The task is already checked off, so this is plan text only.
3. **README and ARCHITECTURE in-image command, D14: the eager pass runs only if the dynamic pass passes (`... --tool-discovery dynamic && ... --tool-discovery eager`).** After a dynamic failure there is no eager count to record. This is reasonable fail-fast behaviour, and the record just needs a rerun after the fix.
4. **`tests/protocol.py:265-269` (`ModeClient.call_tool`): `raise ToolError(result.content[0].text)` assumes every error result starts with a text block.** An error result with empty or non-text content would surface as `IndexError` or `AttributeError` rather than `ToolError`. This affects tests only, and every current error path returns text.

One editorial Nit outside the failure lens: `notes.md#in-image-test-command` has a garbled sentence, "The final form: Rebuild the image first after any change to …".

I found nothing new on the already-decided items (I9, I15, I17, I18, I19).
