## Phase 01 impl-review: scope lens

I reviewed `git diff cbe8023` against plan.md (R1–R8, D2–D4) and phases/01-kit-upgrade.md. I also read the installed kit (`.venv/.../mcp_service_kit/server.py`, `config.py`) to check how it behaves next to the new code.

Several things hold at the scope the plan promises:
- **R1 and R2:** the lock pins the kit at `v0.4.0#a90a076f…` (uv.lock:645) and fastmcp at 4.2.10.
- **R7 refusal:** the "refuses to start" check raises `ValueError` in `validate_configuration` before `initialize`.
- **Test-pass split:** the protocol marker skips the protocol tests only in the eager pass, and the recorded counts are 96 in the dynamic pass and 53 passed + 43 skipped in the eager pass.
- **Config mutations:** `runner.timeout_s` and `pandoc.config.max_input_bytes` are read on every call, so the tests that change them reach the live objects.
- **R5 normalization:** `upload_id` is `uuid4().hex`, so the `DOC_ID` regex normalizes it too.

### Major

**M1 · In the dynamic pass, the old tests never use the proxied path, and ARCHITECTURE.md says they do (R8, D4).**
- **Location:** tests/test_server.py:66-300. Every pre-existing test calls `client.call_tool("<pandoc tool>", …)` directly. Only the 4 new tests at :306-337 go through `call(client, tool_discovery, …)`.
- **Docs claim the opposite:** docs/ARCHITECTURE.md (Testing section, added in this diff) says "Tests call tools with `tests/protocol.py`'s `call()`: through `call_tool` in dynamic mode, directly in eager mode."
- **What the dynamic pass actually checks:** the kit still lets clients call hidden tools directly (notes.md "Spike"). So apart from the 4 new tests and the listing/instructions tests, the `--tool-discovery dynamic` pass runs the same direct calls as the eager pass.
- **Failure scenario:** a regression that only affects the `call_tool` proxy (how arguments are forwarded or coerced, or middleware running twice per notes.md#kit-changes) breaks one of these for a dynamic client:
  - `resources=[id,…]`
  - `input_path` / `output_path` on stdio
  - `sandbox`
  - `filters` / `defaults` success
  - upload limits ("at most 3")
  - `test_bad_requests_are_tool_errors` messages

  The suite still passes in both modes. R5 parity covers only 7 cases + get_document + uploads, so it does not bridge the gap.
- **Contract:** R8 says "Every pre-existing behavior holds in both modes". D4 says the suite "runs once per mode" to show that.
- **Test that would expose it:** route the test_server.py calls through `call(client, tool_discovery, …)`, as the ARCHITECTURE text already claims. Alternatively, correct the doc and accept the smaller scope.

### Nits

- **N1 · stdio subprocess is not isolated from the repo's `.env` outside the image** (tests/protocol.py:51-57 `stdio_env`; R7 stdio scenario).
  - The kit's `main()` calls `load_dotenv()` (kit server.py ~574). `find_dotenv` walks up from the kit's file in `.venv/lib/.../site-packages` to the repo root, where `.env` exists and defines `PANDOC_MCP_TOKEN`.
  - So outside the image, a stdio subprocess gets the token back after `stdio_env` stripped it. "stdio needs no token" then isn't tested, and the docstring "without MCP_* or PANDOC_MCP_*" is false.
  - It is a Nit because in the image `.env` is in `.dockerignore` and isn't mounted, and pandoc is missing locally, so these tests are skipped there.
- **N2 · The real default mode (nothing set) is never tested** (tests/conftest.py:53 always sets `config.server.tool_discovery`; protocol.py:87 always passes `--tool-discovery`; R3 "Given default config").
  - If a future kit changes its default, no test notices. Only the recorded docker run in reviews.md covers it.
- **N3 · R5 parity runs only on memory and HTTP** (test_protocol.py:70,80), not stdio. R5 says "for every tool" with no transport limit; task 3.2 doesn't name transports either.
- **N4 · R4 bootstrap and `get_instructions` equality are checked only on the memory transport** (test_server.py:51-63), not over HTTP or stdio.
- **N5 · R8 scenario 2 doesn't compare against the in-memory result** (test_protocol.py:170-184). It applies the same assertions on each transport, including memory. That is acceptable but weaker than "the same result as in-memory".
- **N6 · The stdio server runs with a different config from the in-memory and deployed servers** (`stdio_env`). It strips the image's `PANDOC_MCP_PUPPETEER_CONFIG` (Dockerfile ENV). Only mermaid is affected, and no transport test uses mermaid.
- **N7 · Compose doesn't pass `MCP_TOOL_SEARCH_MAX_RESULTS`** (docker-compose.yml:9). README's variables table lists it next to `MCP_TOOL_DISCOVERY`, so an operator setting it in `.env` sees no effect under compose. Other `MCP_*` rows have the same pre-existing gap.
- **N8 · `requires_pandoc` is applied module-wide in test_protocol.py:19.** That includes `test_http_without_token_refuses_to_start`, which fails in `validate_configuration` before pandoc is probed. So the fail-closed check never runs on a dev machine without pandoc. Low impact, since the image run covers it.

### Files
- /home/geo/develop/projects/pandoc-mcp/tests/test_server.py
- /home/geo/develop/projects/pandoc-mcp/tests/protocol.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_protocol.py
- /home/geo/develop/projects/pandoc-mcp/tests/conftest.py
- /home/geo/develop/projects/pandoc-mcp/docs/ARCHITECTURE.md
- /home/geo/develop/projects/pandoc-mcp/docker-compose.yml
