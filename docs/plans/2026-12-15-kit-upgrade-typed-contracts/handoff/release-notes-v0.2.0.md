Typed tool contracts, on mcp-service-kit v0.4.0. Programs such as mx-knowledge can now discover, call and validate every pandoc-mcp tool without an LLM reading prose.

**Contract docs:** [docs/tool-contracts.md](https://github.com/geosp/pandoc-mcp/blob/v0.2.0/docs/tool-contracts.md) · **Changelog:** [CHANGELOG.md](https://github.com/geosp/pandoc-mcp/blob/v0.2.0/CHANGELOG.md) · **Example client:** [examples/contract_client.py](https://github.com/geosp/pandoc-mcp/blob/v0.2.0/examples/contract_client.py)

## Breaking: dynamic tool discovery is the default

`tools/list` now shows `search_tools`, `call_tool` and `get_instructions`. Find a tool by its exact name with `search_tools` (its entry carries `inputSchema` and `outputSchema`), then run it with `call_tool {"name", "arguments"}`. Direct `tools/call` still works. Clients that only read `tools/list` should move to search → call, or the operator sets `MCP_TOOL_DISCOVERY=eager`, which restores the five tools.

## What's new

- **Typed replies.** All five tools advertise an `outputSchema`, and every success's `structuredContent` validates against it in both discovery modes. The schemas are open to keys a later release adds. Existing keys and text blocks are unchanged.
- **Inline availability.** `convert_document` and `get_document` add `inline_content` (`text`, `resource` or `none`) and `not_inline_reason` (`not_requested`, `too_large` or null), so a client knows whether `content[1]` holds the document or it must use `url`.
- **Error codes.** Every anticipated failure returns `isError` with `{"error": {"code", "message", "details"?}}`: 15 codes plus the kit's `output_validation_failed`. Messages are unchanged, and FastMCP clients still raise `ToolError`. Unexpected faults return `internal_error` with only the tool and the exception class.
- **Logs.** uvicorn's access log is off, and no log line pairs a document id with its filename at any level, so download and upload URLs stay out of the logs.
- **Pandoc's JSON AST** (`output_format: "json"`) is documented as-is, with its `pandoc-api-version`; DOCX/EPUB/HTML ingestion and PDF/DOCX/PPTX publishing are covered by tests.
- `serverInfo.version` is the package version.

## Upgrading

1. Before rebuilding, tag the image the running container uses: `docker tag $(docker inspect -f '{{.Image}}' <container>) pandoc-mcp:0.1.0`.
2. If a client still reads `tools/list`, set `MCP_TOOL_DISCOVERY=eager` in `.env` first.
3. Check out `v0.2.0`, rebuild and restart while idle (a restart drops open upload links). The document store is unchanged; there is no data step.

**Rollback:** if only discovery hurts, set `MCP_TOOL_DISCOVERY=eager` on 0.2.0. Otherwise roll back consumers that rely on the schemas or codes first, then `docker tag pandoc-mcp:0.1.0 pandoc-mcp:latest && docker compose up -d --no-build`.

## Verified with

mcp-service-kit v0.4.0 (`a90a076`), FastMCP 4.2.10, pandoc 3.12.1. In-image suite in both discovery modes (210 passed in the dynamic pass; 105 passed, 105 skipped in the eager pass), `ruff`, `uv lock --check`, the contract-docs check, and a live run of the example client over Streamable HTTP and stdio in both modes. Details: #4.
