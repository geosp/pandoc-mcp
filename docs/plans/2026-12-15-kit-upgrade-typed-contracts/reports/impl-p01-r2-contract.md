## Phase 01 impl-review (round 2): contract lens

Diff reviewed: `cbe8023..HEAD` (0406296), in /home/geo/develop/projects/pandoc-mcp.

**Verdict: no Blockers and no Majors.** Every R1–R8 scenario and the D2/D3/D4 rules have code that enforces them. All but two have a test that would fail if the code regressed. Those two are N1 (R3's environment-variable path) and N3 (R7's stdio case with the token unset). The round-1 fixes I1–I22 are present and correct. The Nits below are the gaps that remain. Nothing in them re-raises I9, I15, I17, I18 or I19.

### 1. Promises: what enforces each, and the test that would fail

| Promise | Enforced at | Test that fails without it |
|---|---|---|
| R1: kit pinned at tag v0.4.0#a90a076, never a branch | pyproject.toml:15; uv.lock:645 (`rev=v0.4.0#a90a076f…`) | `uv lock --check` (recorded in reviews.md). No pytest, which is acceptable under D14. |
| R2: fastmcp `>=4.1.3,<4.3` | pyproject.toml:14; uv.lock:372 (4.2.10) | `uv lock --check` (recorded). |
| R3 s1: the default lists exactly the 3 discovery tools | kit default; the AppConfig server default_factory (config.py:108) | test_protocol.py:37 `test_lists_tools_and_instructions[*-dynamic]`; test_protocol.py:59 `test_stdio_without_flag_uses_dynamic` |
| R3 s2: eager lists the 5 tools | kit | test_protocol.py:37 `[*-eager]`; test_server.py:25 |
| R3 body: `MCP_TOOL_DISCOVERY=eager` from the environment | kit's `BaseServerConfig` (env_prefix `MCP_`); docker-compose.yml:9 | **None automated** (N1) |
| R4 s1: bootstrap phrases | server.py:59-68 `BOOTSTRAP_RULES`; server.py:92-96 `bootstrap_instructions()` | test_server.py:37 checks every phrase (memory only); test_protocol.py:48 checks `get_instructions` and "shared secrets" on all 3 transports |
| R4 s2: full text via `get_instructions` (dynamic) or initialize (eager) | server.py:20-55; kit | test_protocol.py:45,49; test_server.py:41,51 |
| R5: proxied equals direct, success and tool failure, every tool | kit | test_protocol.py:108, :120, :131 on memory, HTTP and stdio. Successes cover every tool; failures cover all four tools that can fail (list_assets has no failure). |
| R6: exact name returns that tool when max_results=1 | kit `ExactNameSearchTransform` | test_protocol.py:146 (memory, HTTP) |
| R7 s1: no token or empty token makes HTTP refuse to start | server.py:102-109 | test_protocol.py:166 `[unset/empty × both modes]` |
| R7 s2: 401 with no or wrong token, including `search_tools` | auth.py; kit | test_protocol.py:176 |
| R7 s3: `--no-auth` serves and warns | kit | test_protocol.py:194 |
| R7 s4: stdio works without a token | server.py:104-105 (the check applies to HTTP only) | test_protocol.py:204. The child process has the token set but empty, never unset (N3). |
| R8 s1: suite passes in both modes | conftest.py:22-56; protocol.py:55-86 `call`/`ModeClient`/`open_client` | test_server.py:54 `test_calls_take_the_modes_path`; the eager and dynamic runs are recorded in reviews.md |
| R8 s2: stdio and HTTP give the in-memory result | n/a | test_protocol.py:229 |
| R8 s3: HTTP upload flow and download; stdio refuses upload links | n/a | test_protocol.py:241, :261 |
| R8 / task 3.6: TeX confinement, timeout, size limit, asset path | runner.py:65; results.py:20 | test_server.py:316, :323, :146, :133-136 |
| D2: newest FastMCP allowed; `jsonschema` and `httpx2` in dev | pyproject.toml:25-26; uv.lock:721-728 | lock check |
| D3: only the `bootstrap_instructions()` override; builds on the kit's text | server.py:95 | test_server.py:46 (starts with the kit's text) |
| D4: the option sets the mode; protocol tests run in the dynamic pass only | conftest.py:22-36, 49-55 | the skip counts in the eager run (recorded) |

### 2. Universal claims

- **"every ordinary test server" (D4):** checked all of them: `server` (conftest.py:60), `http_server` (test_server.py:206), the direct `make_server` call at test_server.py:165, and test_mermaid.py. All take `app_config`'s mode and call through `open_client`. Missed: none.
- **"every pre-existing behavior … in both modes" (R8):** every test that existed at `cbe8023` is still present (the function list matches) and now goes through `ModeClient`. Missed: none.
- **"stdio runs with no `MCP_*` variables" (notes.md#d4):** holds only for the inherited environment. The child process's `load_dotenv()` re-reads the repository's `.env` (N2).
- **"`/mcp` … only with the bearer token, discovery tools included" (R7):** tested for `tools/list` and for `tools/call` of `search_tools`. Auth is checked per endpoint, not per method, so these two cover the route. Missed: none.

### 3. Findings

All Nits; there are no Blockers or Majors.

- **N1.** tests/protocol.py:96-110 and test_protocol.py:52-62. R3 and Rollout step 3: no automated test sets `MCP_TOOL_DISCOVERY=eager` in the environment and checks for five tools.
  - `stdio_env` strips every `MCP_*` variable, and `test_default_mode_is_dynamic` only checks the kit's own `BaseServerConfig()`, not `AppConfig().server`.
  - Regression it would miss: `AppConfig.server` is built at import time, i.e. before `main()` calls `load_dotenv()`. Then `MCP_TOOL_DISCOVERY=eager` in `.env` (Rollout step 3, .env.example:9) is silently ignored, and the suite stays green.
  - The only proof today is the one manual container run recorded in reviews.md (verification, "Eager mode from the environment").
  - Would observe it: a stdio `connect(..., mode=None)` with `MCP_TOOL_DISCOVERY=eager` added to `stdio_env`, asserting `PANDOC_TOOLS`.
- **N2.** tests/protocol.py:96-102. D4 / notes.md#d4 ("with no `MCP_*` variables"): the stdio child still loads the repository's `.env`.
  - The kit calls `load_dotenv()`, whose `find_dotenv` walks up from the kit's location in `.venv/…/site-packages` to the repository root. `stdio_env` blanks only `PANDOC_MCP_TOKEN`.
  - Scenario: a developer follows .env.example:9 and sets `MCP_TOOL_DISCOVERY=eager` in `.env`. `test_stdio_without_flag_uses_dynamic` then fails locally.
  - Similarly, `PANDOC_MCP_MAX_INLINE_*` or `PANDOC_MCP_TIMEOUT_S` in `.env` would make `test_conversions_match_in_memory` (stdio) differ from the in-memory server.
  - It doesn't affect the in-image run: `.dockerignore` excludes `.env`.
  - This is new evidence beyond I4, whose fix covered the token only. The current local `.env` holds only `PANDOC_MCP_TOKEN`.
- **N3.** tests/protocol.py:102 and test_protocol.py:204. R7 s4 ("no token configured"): the stdio child always gets `PANDOC_MCP_TOKEN=""`, so the unset case never runs in a real stdio process.
  - In-memory tests with `token=None` cover the same code path, and server.py:104-108 treats `""` and `None` alike.
  - This is weak coverage, not a defect.
- **N4.** README.md:49-50. R5: "a call through `call_tool` returns exactly what a direct call returns" overstates the guarantee.
  - FastMCP's own failures (unknown tool, bad arguments) differ by path, e.g. "Error calling tool 'call_tool': Unknown tool: 'nope'" (notes.md Probe). R5 and task 3.2 exclude these cases explicitly.
  - Effect: a client author reading the README expects matching error text for argument errors.
- **N5.** README.md:47. "as before v0.4.0 of the kit": dynamic became the default in kit 0.3.0 (notes.md#kit-changes), so this should say before 0.3.0, or "before this release".
- **N6.** docker-compose.yml:10. Task 4.1 / I16: `${MCP_TOOL_SEARCH_MAX_RESULTS:-5}` hard-codes the kit's default (kit config.py:124). If the kit changes its default, compose deployments keep 5. Passing the variable only when it is set would avoid the drift. Task 4.1 asked for a `dynamic` default only for `MCP_TOOL_DISCOVERY`.
- **N7.** test_server.py:25-34 and :37-51 vs test_protocol.py:37-49. Tasks 2.1, 2.2 and 3.1: three tests assert overlapping things (tool names per mode, eager instructions == `INSTRUCTIONS`, `get_instructions` == `INSTRUCTIONS`). Each task asked for its own test, so this is acceptable churn; the drift risk is low because all three compare with one constant.
- **N8.** test_server.py:21 and test_mermaid.py:32. Task 3.1 / I11: a pre-existing `blob()` helper is duplicated. The diff moved `docx_text`, `MARKDOWN`, `BASE_URL` and `TOKEN` into tests/protocol.py but left `blob()` in both files.
- **N9.** conftest.py:16-19 vs protocol.py:33-37. Task 3.1: the shared test constants are split across two modules.
  - `DISCOVERY_MODES`, `PANDOC_TOOLS` and `DISCOVERY_TOOLS` live in conftest.py, while `TRANSPORTS`, `TOKEN`, `BASE_URL` and `MARKDOWN` live in protocol.py.
  - test_protocol.py imports from both.
  - This is placement only; nothing breaks.
- **N10.** server.py:59-68 vs server.py:42-53. R4: `BOOTSTRAP_RULES` restates rules from `INSTRUCTIONS` (names not paths, never ask for the token, shared secrets, the upload flow). R4 requires the restatement. Only the phrase list at test_server.py:47-49 links the two, so changing a rule in `INSTRUCTIONS` won't flag the bootstrap copy.
- **N11.** test_server.py:218 vs test_protocol.py:176. R7: `test_http_requires_token` (pre-existing, `/mcp` with `{}` → 401) is a subset of the new 401 test. It overlaps rather than conflicts.

### 4. Reuse and placement

New items:
- **tests/protocol.py:** `docx_text`, `make_server`, `call`, `ModeClient`, `open_client`, `Connection`, `stdio_env`, `connect`, and the constants.
- **tests/conftest.py:** the `--tool-discovery` option, `pytest_collection_modifyitems`, the `tool_discovery` fixture, the shared `server` fixture, and the mode/tool-set constants.
- **tests/test_protocol.py:** `normalized`, `both_ways`, `rpc`, `conversions`.
- **server.py:** `BOOTSTRAP_RULES` and `bootstrap_instructions()`.

What I checked:
- `bootstrap_instructions()` builds on the kit's `discovery.bootstrap_instructions` and doesn't copy it.
- `ModeClient` reuses `call()`.
- There is one `make_server` and one `server` fixture.
- The kit (`mcp_service_kit/discovery.py`, `server.py`) has no equivalent test harness to reuse. The `http_server` vs `connect` duplication is I9, already accepted.

Remaining reuse findings are N6, N8, N9 and N10 above.
