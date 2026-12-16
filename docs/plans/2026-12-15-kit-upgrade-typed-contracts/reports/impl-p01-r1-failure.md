## Impl-review: phase 01 (kit v0.4.0 upgrade), failure lens

**Scope:** `git diff cbe8023` on `feat/3-kit-upgrade-typed-contracts`. The only production code change is `src/pandoc_mcp/server.py`: the bootstrap text, the `bootstrap_instructions()` override and one extra line in `INSTRUCTIONS`. The rest is the pins, the lock, the test helpers and tests, docs, `.env.example` and compose.

**Verdict:** no Blockers. One Major, which comes from the image tag the plan itself prescribes rather than from a deviation from it. The rest are Nits.

### Long-running units and their side effects, in order

**1. Server startup**
- Steps: `main()` → `load_dotenv()` (kit `server.py:577`) → CLI args written to env (`server.py:500-523`) → config → `run()`.
- `run()` steps: `validate_configuration` → `service.initialize()` → `create_mcp_app()` → transport → lifespan collision check (`discovery.py:162-186`).
- `service.initialize()` probes pandoc and runs `store.ensure_directory()` (mkdir); over HTTP it also creates an in-memory `UploadLinks`.
- `create_mcp_app()` logs the auth info or warning, then registers `get_instructions`, the tools, the validator middleware and the search transform.
- If it fails before anything is saved, it exits 1 and leaves at most an empty store directory. A config error is caught at `server.py:373`.
- A restart loses every upload grant (`uploads.py:10-11`). That is documented, and Rollout says to restart while idle.
- An invalid `MCP_TOOL_DISCOVERY` value fails pydantic and exits 1 (fails closed). Under `restart: unless-stopped` that becomes a crash loop. This is acceptable and not a mismatch.

**2. A `convert_document` call, direct or proxied**
- The `call_tool` proxy awaits `ctx.fastmcp.call_tool` in the same task (fastmcp `transforms/search/base.py:386`), so cancellation reaches the tool in both modes.
- Order: `_purge_if_due` (rmtree, `pandoc_service.py:297-302`) → tempdir with input written → `runner.run`. On timeout `runner.run` kills and waits; on cancel it kills (`runner.py:183-190`).
- Then: read output → tempdir removed → `store.save`, which does mkdir, file write, then `meta.json` (`documents.py:140-149`) → log → optional `output_path`.
- A timeout or cancel leaves nothing in the store. The phase 01 timeout test exercises this path through the proxy, and it is sound.

**3. The upload route** (`service.py:126-164`): for each file, `store_upload` then `uploads.record`. Unchanged by this diff.

**4. `check_upload` polling** (`check_upload/tool.py:41-42`): a cancel interrupts `asyncio.sleep` in both modes. The kit middleware is pass-through and catches nothing (`validation.py:140-163`).

**5. In-image test command:** `docker build -t pandoc-mcp .`, then `--rm` runs of the dynamic pass `&&` the eager pass.

**6. Protocol `connect()`** (`tests/protocol.py:351-384`): an AsyncExitStack enters the lifespan, then the http client, then the MCP Client, and closes them in reverse. Stdio uses `keep_alive=False`, so the child process ends when the client exits.

**Overlapping runs:** concurrent pytest processes use separate `tmp_path` and output dirs, and each in-image run is its own `--rm` container. No shared state found.

### Major

**M1 · The test and verification commands rebuild the tag production deploys from.** Concerns the plan's Rollout steps 2 and 5, and R3.
- **Where:** `README.md:246` and `docs/ARCHITECTURE.md:231` (the build was added to ARCHITECTURE in this diff). Both run `docker build -t pandoc-mcp .`, which is `pandoc-mcp:latest`.
- **Evidence:**
  - `docker-compose.yml:4` deploys `image: pandoc-mcp:latest`.
  - Rollout step 2: "unless `pandoc-mcp:0.1.0` already exists, the operator tags the image the running container uses".
  - `reviews.md` records the phase 01 suite as run with "README's in-image command (rebuild, …)". So on the host where it ran, `:latest` is probably already the unreleased branch build.
- **Failure scenario:**
  1. A developer or operator runs the in-image suite on the deploy host. Task 1.2 and task 5.1 both did this.
  2. Before step 2, anything runs `docker compose up -d`: an `.env` edit (step 3 says to edit `.env` "first"), a boot script, and so on.
  3. Compose sees the new image and recreates the container from the unreleased dynamic-default build.
  4. Clients that read `tools/list` lose all five tools before any release.
  5. Step 2 then tags that container's image as `pandoc-mcp:0.1.0`, so step 5's rollback restores the new build, not 0.1.0.
- **Pre-existing part:** the old README already built into this tag. The plan's own task 1.2 and its notes.md#in-image-test-command also prescribe it.
- **Fix:** both the plan and the docs need it. Build tests into a separate tag such as `pandoc-mcp:test` and run that. Have step 2 check the image's kit version or creation date, not only whether the tag exists.
- **Test that would expose it:** none in pytest. A Rollout dry run would: build with the README command, `docker compose up -d`, then `docker inspect -f '{{.Image}}'` on the container and compare it with the 0.1.0 image ID.

### Nits

- **N1** · `tests/protocol.py:342-348` with kit `server.py:577` · D4 · The stdio test child process still loads the repo's `.env`, despite the docstring "without MCP_* or PANDOC_MCP_*". `find_dotenv` walks up from the kit file in `.venv` to the repo root. `.env` exists there and holds `PANDOC_MCP_TOKEN`; any `PANDOC_MCP_*` or `MCP_TOOL_SEARCH_MAX_RESULTS` an operator adds there (Rollout step 3 says to edit `.env`) reaches the child. The mode itself is safe because `--tool-discovery` wins. It doesn't matter in-image, where `.env` is dockerignored, so I rated it Nit. Passing `cwd` doesn't help because the search starts from the file; setting env `DOTENV_PATH`-style or using `-I` won't either. A dummy `PANDOC_MCP_*` in the child env, or just documenting it, is the practical fix.
- **N2** · `docs/ARCHITECTURE.md:221-222` · D4/R8 · The doc says "Tests call tools with `tests/protocol.py`'s `call()`". Only the 4 new tests in `tests/test_server.py:306-337` do; the other 25 `client.call_tool(` calls in `test_server.py` call directly. So in the dynamic pass, sandbox, filters, local paths and uploads are tested only through direct calls, not through `call_tool`. R8 is met literally (every test passes in both modes), but the doc overstates the coverage.
- **N3** · `docker-compose.yml:9`, `README.md:166` · R3 · The README lists `MCP_TOOL_SEARCH_MAX_RESULTS` as a config variable, but compose passes through only `MCP_TOOL_DISCOVERY`. Setting it in `.env` has no effect on the Docker deployment. The task asked only for the discovery variable, so Nit.
- **N4** · `service.py:155-160`, `documents.py:143-148` · R8 · Two partial writes, both pre-existing and unchanged by this diff:
  - If the second file of a multi-file upload fails, the first stays stored and recorded and the grant's remaining count drops. A retry with both files gets 400 "accepts 1 more".
  - A death between `mkdir` and `meta.json` leaves a document with no metadata that `latest()` can still return.

  Listed only because the lens asks for partly applied writes.
- **N5** · `tests/test_server.py:314-319` · R8 · The timeout test depends on pandoc not finishing a docx within 10 ms after spawn; the timer covers only `communicate`, not the spawn (`runner.py:183`). That is safe in practice, since pandoc's startup alone is longer, but it is timing-based.
- **N6** · `tests/test_protocol.py:434-446` · R5 · `normalized()` uses `exclude_none=True` and keeps only three keys, so `meta` and any null-valued field difference between direct and proxied calls aren't compared. That is within R5's wording (content, structuredContent, isError).
- **N7** · `tests/test_protocol.py:523-528` · R7 · The no-token refusal is tested only with `token=None`. The empty-string branch in `server.py` (`not token.get_secret_value()`), which `.env.example`'s `PANDOC_MCP_TOKEN=` would hit, isn't tested because `make_server` turns `""` into None (`tests/protocol.py:331`).
- **N8** · `src/pandoc_mcp/server.py` (the `BOOTSTRAP_INSTRUCTIONS = """Converts…` line) is 120 chars against `line-length = 100`. Ruff passes only because E501 isn't selected. Cosmetic.

### Requirement coverage

- **R1:** met. The lock has the kit at `v0.4.0#a90a076f`.
- **R2:** met. fastmcp is 4.2.10.
- **R3:** met. `tests/test_protocol.py:419-424` covers 3 transports × 2 modes, and an environment-only eager run is recorded.
- **R4:** met. `tests/test_server.py:51-63`.
- **R5:** met. The parity cases in `tests/test_protocol.py:455-499`.
- **R6:** met. `tests/test_protocol.py:504-511`.
- **R7:** met, apart from N7.
- **R8:** met, apart from N2.

Phase 01 needs no `run_http_transport` override (that is R14, phase 02), and `service_version` correctly stays "0.1.0" until R18.

### Files
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/server.py
- /home/geo/develop/projects/pandoc-mcp/tests/protocol.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_protocol.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_server.py
- /home/geo/develop/projects/pandoc-mcp/tests/conftest.py
- /home/geo/develop/projects/pandoc-mcp/README.md
- /home/geo/develop/projects/pandoc-mcp/docs/ARCHITECTURE.md
- /home/geo/develop/projects/pandoc-mcp/docker-compose.yml
- /home/geo/develop/projects/pandoc-mcp/.venv/lib/python3.13/site-packages/mcp_service_kit/server.py
- /home/geo/develop/projects/pandoc-mcp/.venv/lib/python3.13/site-packages/mcp_service_kit/discovery.py
