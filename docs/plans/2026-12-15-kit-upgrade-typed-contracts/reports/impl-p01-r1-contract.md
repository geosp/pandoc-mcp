## Phase 01 impl-review: contract lens

**Verdict:** no Blockers, 2 Majors, 13 Nits. R1–R7 are mostly well enforced and tested. The two Majors are about what the tests can't see:
- The dynamic-mode pass of the existing suite never sends a call through `call_tool`, so it barely checks R8 in that mode.
- One fail-closed branch of R7 (an empty token) has no test.

Scope: `git diff cbe8023..HEAD` (commit c28847f). I read the code and the installed kit 0.4.0 source in `.venv`. I did not run anything.

### Promise map

| Promise | Enforced at | Test that would fail without it |
|---|---|---|
| R1 kit pinned to the `v0.4.0` tag | `pyproject.toml:15`; `uv.lock:643-645` (`rev=v0.4.0#a90a076f`) | No pytest. `uv lock --check` is recorded in `reviews.md` (D14). |
| R2 FastMCP `>=4.1.3,<4.3` | `pyproject.toml:14`; `uv.lock:371-372` (4.2.10) | Same as R1, recorded only. |
| R3 the default lists only the 3 discovery tools | the kit's `config.py:116-117` default | **None**: every test sets the mode explicitly (Nit 1). |
| R3 eager lists the 5 tools | the kit | `test_protocol.py:22-27`; `test_server.py:39-48` |
| R4 bootstrap phrases | `server.py:58-72, 96-98` | `test_server.py:51-63` |
| R4 full text in either mode | `server.py:52-53` (new line), `:93-94` | `test_server.py:53-54, 62-63` |
| R5 proxied equals direct | the kit (D3) | `test_protocol.py:57-102`; `create_upload_link` failure not covered (Nit 2) |
| R6 exact-name search | the kit's `discovery.py` `ExactNameSearchTransform` | `test_protocol.py:106-113` |
| R7 HTTP without a token refuses to start | `server.py:104-111` | `test_protocol.py:126-131`; empty-token branch untested (Major 2) |
| R7 401 with no or a wrong token, `search_tools` included | `auth.py:22-25` plus the kit | `test_protocol.py:134-148` |
| R7 `--no-auth` warning | the kit's `server.py:215` | `test_protocol.py:151-157` |
| R7 stdio needs no token | none needed | `test_protocol.py:160-164`, `:22-27` |
| R8 limits hold in both modes | existing code | `test_server.py:304-337`, run in each pass; see Major 1 |
| R8 stdio and HTTP conversions | the transports | `test_protocol.py:169-185` |
| R8 upload and download over HTTP; refused on stdio | existing code | `test_protocol.py:188-210` |
| D3: no local search or validation code, one hook added | `server.py:96-98` | (none needed) |
| D4: option-driven mode; protocol tests only in the dynamic pass | `conftest.py:20-38, 44-53`, `pyproject.toml:41` | eager pass recorded as 53 passed, 43 skipped |

### Major

**M1 · R8 / D4: the dynamic pass of the existing suite can't observe dynamic-mode behaviour, and ARCHITECTURE.md says it does.**
- **What the docs claim:** `docs/ARCHITECTURE.md` (testing section, added in this diff) says: "Tests call tools with `tests/protocol.py`'s `call()`: through `call_tool` in dynamic mode, directly in eager mode."
- **What the code does:** only the four new tests at `tests/test_server.py:304-337` use `call()`. Every existing test calls `client.call_tool(name)` directly:
  - `tests/test_server.py:66-300`, which covers sandbox, resources, filters, local paths, upload limits and expiry, and the bad-request messages;
  - `tests/test_mermaid.py:38-40`.
- **Why that hides failures:** dynamic mode still serves direct calls to hidden tools (notes.md#spike). So with `--tool-discovery dynamic` these tests take exactly the code path they take in eager mode. Only `tools/list` differs.
- **Failure scenario:** a FastMCP or kit change in the `call_tool` proxy breaks one of these paths for clients that proxy, while direct calls still work. For example:
  - it drops the embedded resource when a conversion has `resources=[…]` and docx output;
  - it rewrites the text of `create_upload_link`'s "max_files can be at most 3" error.

  A dynamic client then sees broken behaviour, but the "dynamic" pass stays green. R5's parity cases cover only seven sample calls.
- **Fix:**
  - Route the existing tests through `call(client, tool_discovery, …)`. They would assert on `is_error` and `content[0].text` instead of `pytest.raises(ToolError)`.
  - Or correct ARCHITECTURE.md and widen the R5 parity cases to the behaviours R8 lists (sandbox, resources, mermaid, upload limits).
- **Test that would expose it:** `test_bad_requests_are_tool_errors` and `test_resources_embed_images`, rewritten to use `call()` and run with `--tool-discovery dynamic`.

**M2 · R7 "fails closed": the empty-token branch is unreachable from the tests.**
- **What enforces it:** `server.py:109`, `token is None or not token.get_secret_value()`.
- **Why it's untested:** the helper `make_server` (`tests/protocol.py:39`) turns `token=""` into `None` (`SecretStr(token) if token else None`). So no test can reach the `not token.get_secret_value()` half.
- **Why it matters:** `.env.example` ships `PANDOC_MCP_TOKEN=`, empty, and pydantic-settings reads that as `SecretStr("")`, not `None`.
- **Failure scenario:**
  1. Someone simplifies the check to `token is None`.
  2. A user copies `.env.example` and runs `pandoc-mcp --mode http`, so docker-compose's `:?` guard never applies.
  3. `create_auth_provider()` returns `BearerTokenVerifier(SecretStr(""))`, which isn't None, so the kit's own check (kit `server.py:206-213`) doesn't fire.
  4. The server starts "authenticated" against an empty secret. `hmac.compare_digest(b"", b"")` is True, so any empty bearer the HTTP layer passes through would verify. I didn't check whether FastMCP rejects an empty bearer first.
- **Test that would expose it:** set `app_config.pandoc.token = SecretStr("")` with `auth_enabled=True` and transport `http`, then assert that `create_asgi_app()` raises `ValueError` matching "PANDOC_MCP_TOKEN must be set".

### Nits
1. `tests/conftest.py:53`, `tests/protocol.py:64,85`: R3's "default config" scenario has no automated test. Every test server and the stdio subprocess set the mode explicitly. The env-only path (`MCP_TOOL_DISCOVERY=eager` with no flag, Rollout step 3) is checked only by the manual run in `reviews.md`. A test that builds `AppConfig()` with no `MCP_*` variables and asserts `tool_discovery == "dynamic"`, plus one stdio run with no flag, would observe both.
2. `tests/test_protocol.py:57-66`: R5 says "every tool", but `create_upload_link` has no failure parity case (for example on memory: "Upload links need the HTTP server"). It raises through the same mechanism as `check_upload`, which is tested, so the risk is low.
3. `tests/test_protocol.py:169-185`: R8 promises "same result as in-memory", but the test only spot-checks the `<em>` text, the filename, the MIME type and `document.xml`. `content[0]`, warnings and size are never compared across transports. Sandbox warnings legitimately differ between HTTP and stdio, so full equality would need normalising.
4. `src/pandoc_mcp/server.py:58-62` vs kit `mcp_service_kit/discovery.py:110-126` (D3, reuse):
   - `BOOTSTRAP_INSTRUCTIONS` copies the kit's generated preamble and repeats `service_description` (`server.py:86`). It could build on `discovery.bootstrap_instructions(self.service_description, True)` and append pandoc's rules. If the kit later rewords or adds a discovery step, this copy goes stale.
   - The rules also repeat `INSTRUCTIONS` (`server.py:42-53` vs `:64-71`), and the test checks phrases only, not that the two agree.
5. `tests/protocol.py:71-81` vs `tests/test_server.py:196-206` (task 3.1): there are now two in-process HTTP harnesses, on different libraries (httpx2 vs httpx). `test_http_requires_token` and `test_upload_link_flow` still use the old one. A change to lifespan or token handling made in one will drift from the other.
6. `tests/test_server.py:322` duplicates `test_oversize_input` at `:137`. The `filters` row of `test_asset_names_are_not_paths` (`:330`) duplicates the parametrized row at `:127`. The only new thing is the `call()` path, which could have been added to the existing tests (task 3.6).
7. Small duplications that can drift:
   - `MARKDOWN` is defined at both `test_protocol.py:32` and `test_server.py:20`.
   - The `word/document.xml` extraction is re-implemented at `test_protocol.py:44-45` and `:182-183` instead of reusing `docx_text` (`test_server.py:34-36`).
   - `BASE_URL` and `TOKEN` (`protocol.py:29-30`) repeat literals in `conftest.py:47` and `test_server.py:201,204`. If `conftest.py`'s base URL changes, `removeprefix(BASE_URL)` silently stops stripping it.
8. `tests/test_mermaid.py:31-35` still has its own `server` fixture, identical to `test_server.py:23-27`. Now that `make_server` is shared, one fixture in `conftest.py` would be natural. This predates the diff.
9. `tests/protocol.py:50-56`: `stdio_env` strips `MCP_*` and `PANDOC_MCP_*`, but the subprocess's `main()` calls `load_dotenv()` (kit `server.py:576`). That walks up from `.venv` and finds the repo-root `.env`, which exists here. Run locally with pandoc installed, the stdio tests pick up the developer's token and other settings, so "no token configured" isn't what they observe. In the image it's fine, because `.dockerignore` excludes `.env`.
10. `tests/test_protocol.py:19`: the module-wide `requires_pandoc` also skips the R7 auth tests (`:126-157`), which convert nothing. On a dev machine without pandoc they never run. I didn't verify whether `service.initialize()` needs pandoc.
11. `tests/conftest.py:32`: the check `"protocol" in item.keywords` also matches a parametrize id or node named "protocol". `item.get_closest_marker("protocol")` is exact.
12. `tests/test_protocol.py:106-113` (R6): I couldn't verify without running whether plain BM25 already ranks every exact name first at `max_results=1`. If it does, this test can't detect a regression in the kit's exact-name logic.
13. Minor doc and style mismatches:
    - ARCHITECTURE.md still says "HTTP routes are tested via `httpx.ASGITransport`"; the tests now use httpx2 as well.
    - `docker-compose.yml` doesn't pass `MCP_TOOL_SEARCH_MAX_RESULTS`, though README documents it as a setting. This follows the existing pattern, and task 4.1 asked only for `MCP_TOOL_DISCOVERY`.
    - `server.py:58` is 122 characters, over the configured line length of 100. Ruff doesn't flag it because E501 isn't selected.

### Files
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/server.py
- /home/geo/develop/projects/pandoc-mcp/tests/protocol.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_protocol.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_server.py
- /home/geo/develop/projects/pandoc-mcp/tests/conftest.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_mermaid.py
- /home/geo/develop/projects/pandoc-mcp/docs/ARCHITECTURE.md
- /home/geo/develop/projects/pandoc-mcp/.env.example
- /home/geo/develop/projects/pandoc-mcp/docker-compose.yml
