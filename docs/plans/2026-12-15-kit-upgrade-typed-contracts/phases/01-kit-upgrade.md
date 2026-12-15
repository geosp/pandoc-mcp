---
phase: 1
title: Kit v0.4.0 upgrade and progressive discovery (#2)
status: in-progress
branch: feat/3-kit-upgrade-typed-contracts
base: cbe802375626caeb2c882903a8a2d21b9f5f0b7c
delivers: [R1, R2, R3, R4, R5, R6, R7, R8]
design_review: { status: passed, rounds: 2, last: 2026-12-15 }
impl_review: { status: changes-requested, rounds: 1, last: 2026-12-15 }
approved: 2026-12-15
---

# Phase 01 · Kit v0.4.0 upgrade and progressive discovery (#2)

## Goal

pandoc-mcp runs on mcp-service-kit v0.4.0, with dynamic discovery by default and eager mode as a
setting. The in-image suite passes in both modes, and the protocol tests prove parity, exact-name
search, authentication and both transports. No tool's contract changes yet; that is phase 02. This
phase must pass its impl-review before phase 02 starts (D1).

## Tasks

### 1. Dependencies

- [x] 1.1 Pin the kit to `v0.4.0` and declare `fastmcp>=4.1.3,<4.3` in `pyproject.toml`. Add `jsonschema>=4.20` and `httpx2` to the dev group, because the tests import both directly, then refresh the lock as notes.md#d2 describes (R1, R2, D2). Verify: `uv lock --check` passes; `grep -A2 'name = "mcp-service-kit"' uv.lock` shows `v0.4.0#a90a076`, and fastmcp is 4.2.x.
- [x] 1.2 Rebuild the image from the frozen lock (D2). Verify: `docker build -t pandoc-mcp .` succeeds; inside the image, `uv pip show mcp-service-kit fastmcp` shows 0.4.0 and the locked FastMCP.

### 2. Discovery modes

- [x] 2.1 Add the `--tool-discovery` pytest option. The `app_config` fixture sets the mode from it and drops `MCP_TOOL_DISCOVERY` and `MCP_TOOL_SEARCH_MAX_RESULTS` from the environment (D4). Make `test_tools_and_instructions` check each mode's listed tools and instructions: in eager mode the init instructions contain `contents_base64`; in dynamic mode `get_instructions` does (R3). Verify: the in-image suite passes with `--tool-discovery dynamic` and with `--tool-discovery eager`.
- [x] 2.2 Override `PandocMCPServer.bootstrap_instructions()` with a short text. It states the workflow and the security rules from R4 and points to `get_instructions`. `INSTRUCTIONS` stays the full text and gains one line: download URLs work without the token, so treat them as shared secrets (R4, D3). Verify: a test reads the initialize instructions in dynamic mode, checks each required phrase, and reads `get_instructions` back equal to `INSTRUCTIONS`; in eager mode the initialize instructions equal `INSTRUCTIONS`.

### 3. Protocol tests

- [x] 3.1 Add the test helpers `tests/protocol.py`: `connect(transport, mode)` for memory, Streamable HTTP over ASGI with the bearer token, and a stdio subprocess, plus `call(client, mode, name, args)`. The protocol tests pin their mode and run only in the default `dynamic` pass (D4, notes.md#d4). Verify: a smoke test lists tools on all 3 transports × 2 modes, and the eager pass doesn't rerun it.
- [x] 3.2 Add the parity tests: for each tool, in dynamic mode, compare the direct and the proxied `CallToolResult` on success (an html text conversion, a docx embedded resource, `inline=false`, get_document, list_assets, and, over HTTP, create_upload_link and check_upload) and on failure (a bad format, an unknown document, an unknown upload_id) (R5). Before comparing, normalize the minted values: the id, URL, upload URL and id in both `structuredContent` and `content[0]`, plus the docx blob, compared by its decoded `word/document.xml` (R5). Failure cases are the tool's own errors, not FastMCP's unknown-tool or bad-argument text, which differs by path. Verify: `content`, `structuredContent` and `isError` are equal in every case after normalizing.
- [x] 3.3 Add the exact-name tests: with `tool_search_max_results=1`, search each of the five names (R6). Verify: the single result has the searched name, in memory and HTTP.
- [x] 3.4 Add the auth tests, in both modes (R7):
  - HTTP with auth enabled and no token fails `create_asgi_app()` with `ValueError`;
  - `--no-auth` serves without a token;
  - `/mcp` with no token or a wrong token gets 401, including a `search_tools` request;
  - the right token works;
  - `--no-auth` logs the kit's "Authentication is disabled" warning (`caplog`);
  - stdio connects without a token.

  Verify: the tests pass in-image.
- [x] 3.5 Add the transport tests, over stdio and Streamable HTTP in both modes (R8):
  - an html conversion and a docx conversion (the embedded resource decodes to a zip with `word/document.xml`);
  - over HTTP only: the full upload-link flow and a download by URL.

  Verify: the results match the in-memory expectations.
- [x] 3.6 Add regression tests for the security limits #2 says to keep, in both modes (R8):
  - TeX confinement: raw `\input{/etc/passwd}` to PDF fails with the openin hint;
  - the timeout: with `server.service.pandoc.runner.timeout_s = 0.01`, a conversion fails with today's "did not finish" text;
  - `max_input_bytes` still refuses oversized input;
  - a path-like asset name is refused.

  Verify: the tests pass in-image; the PDF case is skipped only when xelatex is missing.

### 4. Docs and deployment

- [x] 4.1 Update `README.md`:
  - the kit version;
  - discovery modes, including the `MCP_TOOL_DISCOVERY` and `MCP_TOOL_SEARCH_MAX_RESULTS` rows;
  - the `--tool-discovery` flag and what clients now see;
  - the auth behavior: fail-closed HTTP and `--no-auth`;
  - the in-image test commands for both modes.

  Replace the documented in-image test command (README and ARCHITECTURE) with notes.md's phase 01 form: it mounts `src`, `tests` and `docs`, and runs both modes. Also update the code-layers and testing sections of `docs/ARCHITECTURE.md`, add an optional `MCP_TOOL_DISCOVERY` line to `.env.example`, and pass it through in `docker-compose.yml` (default `dynamic`) (R3, R7). Correct the Dockerfile comment that kit 0.2.1 made stale (notes.md#kit-changes). Verify: `PANDOC_MCP_TOKEN=x docker compose config` shows the variable; a container started with `MCP_TOOL_DISCOVERY=eager` set only in its environment (no CLI flag) lists the five tools in `tools/list` (R3, Rollout step 3); a reader can switch modes from the README alone.

### 5. Verification

- [x] 5.1 Run the checks and record each command and result in the phase's `reviews.md` entry, for the PR (R8, D14):
  - the in-image suite in both modes, with notes.md's command after a rebuild;
  - `uv run ruff check`;
  - `uv lock --check`.

  Verify: all pass, and the counts are recorded.
- [ ] 5.2 Commit phase 01 on the branch. Then run `/impl-review` for phase 01 and settle every Blocker and Major before phase 02 starts (D1). Verify: `reviews.md` records phase 01 impl-review as passed.
