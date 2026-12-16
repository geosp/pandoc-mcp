# Changelog

## 0.2.0

Typed tool contracts, on mcp-service-kit v0.4.0. Clients that read `tools/list` should read
"Discovery" first; [docs/tool-contracts.md](docs/tool-contracts.md) has the full contract and
"Migrating to 0.2.0".

### Discovery (breaking for clients that read `tools/list`)

- mcp-service-kit is pinned to its `v0.4.0` tag and FastMCP to `>=4.1.3,<4.3`.
- Dynamic tool discovery is the default: `tools/list` shows `search_tools`, `call_tool` and
  `get_instructions`. Search with a tool's exact name and run it with `call_tool`; direct calls
  still work. `MCP_TOOL_DISCOVERY=eager` (or `--tool-discovery eager`) lists the five tools as
  before. `MCP_TOOL_SEARCH_MAX_RESULTS` caps one search.
- In dynamic mode the initialize instructions are a short summary of the workflow and the
  safety rules; `get_instructions` returns the full text.

### Typed replies

- Every tool advertises an `outputSchema`, and every success's `structuredContent` validates
  against it, in both discovery modes. The kit reports a reply that breaks its schema as
  `output_validation_failed`.
- `convert_document` and `get_document` add `inline_content` (`text`, `resource` or `none`) and
  `not_inline_reason` (`not_requested`, `too_large` or null). Existing keys and text blocks are
  unchanged.

### Error codes

- Every anticipated failure returns `isError` with `structuredContent.error`: a stable `code`,
  the message, and `details` where useful (`limit_bytes`, `limit`, `kind` and `available`,
  `filename`, `hint`). Messages are unchanged, and FastMCP clients still raise `ToolError`.
- An unexpected fault returns `internal_error` with only the tool and the exception class, and
  is logged without its message.
- Errors reading or writing `input_path` or `output_path` on a stdio server return
  `local_path_error` instead of an unexpected fault.

### Logs

- uvicorn's access log is off, and upload log lines no longer hold file names, so upload tokens
  and download URLs stay out of the logs. If you run `create_asgi_app()` under your own uvicorn,
  turn its access log off.

### Other

- `serverInfo.version` comes from the package version.
- `examples/contract_client.py` drives every workflow without an LLM.
- The tests run in both discovery modes and over stdio and Streamable HTTP.

### Migrating

1. Before rebuilding, tag the image the running container uses as `pandoc-mcp:0.1.0`.
2. If a client still reads `tools/list`, set `MCP_TOOL_DISCOVERY=eager` in `.env` first.
3. Rebuild and restart while idle: a restart drops open upload links. The document store is
   unchanged.
4. Rollback: set eager mode on 0.2.0 if only discovery hurts; otherwise
   `docker tag pandoc-mcp:0.1.0 pandoc-mcp:latest && docker compose up -d --no-build`.

## 0.1.0

First release: Pandoc document conversion over MCP, with upload links and image resources.
