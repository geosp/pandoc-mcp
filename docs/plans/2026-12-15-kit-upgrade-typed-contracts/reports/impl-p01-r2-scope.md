Scope-lens review of phase 01 (diff `cbe8023..HEAD`, R1–R8)

I found no Blockers and no Majors. Each mechanism holds at the scope the plan promises:
- **Search cap.** `tool_search_max_results` is set per server config, and `test_exact_name_search` creates a new server per connection.
- **Mode option.** `--tool-discovery` is read per test through `app_config`. Protocol tests are skipped only in the eager pass (`conftest.py:pytest_collection_modifyitems`).
- **Runtime limits.** The runner timeout and `max_input_bytes` are read at call time, and the tests set them on the live server.
- **Upload links.** The per-process link counter and TTL are unchanged.
- **Fixed in round 1.** The I1 fix (`ModeClient`) does send every ordinary test through `call_tool` in the dynamic pass, including the `http_server` harness (`test_server.py:216`). The I3 empty-token fix holds through `validate_configuration`, which runs before `create_mcp_app` (kit `server.py:314, 361`).
- **Lock.** It resolves the kit at `v0.4.0#a90a076f` and fastmcp at 4.2.10 (R1, R2).

The mismatches I found are all Nits. Each line gives the location, what is wrong and why it is only a Nit.

- N1 · `tests/protocol.py:96-108` (`stdio_env`), R7/R8/D4. Only the token is pinned against the kit's `load_dotenv()`. dotenv's `find_dotenv()` walks up from the kit's file in `.venv`, so it finds the repo-root `.env`, and fills in every `MCP_*` and `PANDOC_MCP_*` variable that `stdio_env` removed. New evidence beyond I4: this diff's `.env.example:7-9` now suggests `MCP_TOOL_DISCOVERY=eager`, and Rollout step 3 tells operators to set it in `.env`. On a machine with pandoc and that `.env`:
  - `test_stdio_without_flag_uses_dynamic` sees eager and fails.
  - A `.env` with `MCP_TOOL_DISCOVERY=dynamic` would hide a change to the kit's default, so the test passes when it shouldn't.
  - `PANDOC_MCP_MAX_INLINE_BYTES` or `PANDOC_MCP_MAX_INLINE_CHARS` in `.env` changes the stdio side of `test_conversions_match_in_memory` but not the memory side.

  It is a Nit because the image doesn't contain `.env` (`.dockerignore:4`, and it isn't mounted), so the in-image suite is unaffected. Test that would expose it: a local run with `MCP_TOOL_DISCOVERY=eager` in `.env`. Fix: set `MCP_TOOL_DISCOVERY` explicitly in the child's env, or pass `load_env`-proof values for every variable the comparison depends on.
- N2 · `tests/protocol.py:76-80` (`ModeClient.call_tool`), R8 (and R12 scenario 2 next phase). Both passes now call `call_tool_mcp`, and the helper raises `ToolError(result.content[0].text)` itself. No test still uses `fastmcp.Client.call_tool` on a failure; before this diff every error test did. Every `pytest.raises(ToolError, match=...)` therefore passes because of the helper's own code. If FastMCP 4.2.x changed whether `Client.call_tool` raises, or what text it raises, no test would notice. It is a Nit because the wire result (`isError` plus the text) is still checked. In the eager pass, `ModeClient` could call the real `Client.call_tool`.
- N3 · `tests/test_protocol.py:210-236` (`conversions` / `test_conversions_match_in_memory`), R8 "same result as in-memory". The HTTP side runs an HTTP-config server (sandbox on, `service.py:66`). The memory side always runs a stdio-config server (sandbox off). The test then sets the docx size and byte count to placeholders, which hides that difference. The comparison mixes up "transport" with "server config", and an HTTP-only change in the docx outside `word/document.xml` would pass. Separately, the HTTP sandbox wiring (`sandbox=not local_paths`) is never checked end to end. `test_sandbox_keeps_server_files_out_of_outputs` sets the flag by hand. It is a Nit because `test_local_paths_refused_over_http` pins `local_paths` off over HTTP, and the sandbox follows from that in one line. Better comparator: a memory client on the HTTP server's own `_mcp_app`. Better HTTP check: send `![x](/etc/hostname)` over HTTP and check the warning.
- N4 · `tests/test_protocol.py:155-162`, R6/R3. The search cap is only tested at 1, set directly on the config object. `MCP_TOOL_SEARCH_MAX_RESULTS` from the environment or the CLI (which README:164 and compose document) is never shown to reach the server. It is a Nit because the env and CLI mapping is the kit's (D3).
- N5 · `tests/test_protocol.py:203-209`, R7. `--no-auth` is tested by setting `auth_enabled=False`, not through the CLI flag or `MCP_AUTH_ENABLED=false`. It is a Nit for the same reason: the kit's CLI does the mapping (`apply_cli_args_to_environment`).
- N6 · `tests/test_protocol.py:178-191`, R7. The 401 checks use only POST JSON-RPC bodies with no session. GET (the SSE stream) and DELETE on `/mcp` without a token are never tried. It is a Nit because FastMCP's auth middleware sits in front of the whole route.
- N7 · `tests/protocol.py:99` (`stdio_env`), R7 "stdio and no token configured". The stdio child always gets `PANDOC_MCP_TOKEN=""`, so the subprocess never runs with the token truly unset. It is a Nit because the memory tests cover stdio config with `token=None`.
- N8 · `src/pandoc_mcp/server.py:92-96`, D3/R4. The override passes `has_detailed=True` as a fixed value. The kit computes it as `bool(self.instructions)` (kit `server.py:222`). If `INSTRUCTIONS` were ever empty, the bootstrap text would point clients to a `get_instructions` that doesn't exist. It is a Nit because `INSTRUCTIONS` is a non-empty constant. Passing `bool(self.instructions)` would follow the kit.
- N9 · `docker-compose.yml:10`, R3. `MCP_TOOL_SEARCH_MAX_RESULTS: ${...:-5}` repeats the kit's default as a fixed value. If a later kit changes its default, compose would keep 5 without anyone noticing. It is a Nit because 5 is today's default and README says so. Passing the variable only when it is set would avoid this.

I re-checked the already-decided items I9, I15 and I17–I19 and have no new evidence on them. Files reviewed:
- `/home/geo/develop/projects/pandoc-mcp/tests/protocol.py`
- `/home/geo/develop/projects/pandoc-mcp/tests/test_protocol.py`
- `/home/geo/develop/projects/pandoc-mcp/tests/test_server.py`
- `/home/geo/develop/projects/pandoc-mcp/tests/conftest.py`
- `/home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/server.py`
- `/home/geo/develop/projects/pandoc-mcp/docker-compose.yml`
- `/home/geo/develop/projects/pandoc-mcp/.env.example`
