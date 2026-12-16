pandoc-mcp's contract-capable release is out: **[v0.2.0](https://github.com/geosp/pandoc-mcp/releases/tag/v0.2.0)**, on mcp-service-kit v0.4.0 (geosp/pandoc-mcp#4, closing geosp/pandoc-mcp#2 and geosp/pandoc-mcp#1). Pin the tag `v0.2.0` for the live integration tests.

- **Contract:** [docs/tool-contracts.md](https://github.com/geosp/pandoc-mcp/blob/v0.2.0/docs/tool-contracts.md): the reply fields and error codes (both generated from the code), discovery, inline vs URL transfer, upload links, the JSON AST, sandboxing and versioning.
- **Migration notes:** ["Migrating to 0.2.0"](https://github.com/geosp/pandoc-mcp/blob/v0.2.0/docs/tool-contracts.md#migrating-to-020) and the [CHANGELOG](https://github.com/geosp/pandoc-mcp/blob/v0.2.0/CHANGELOG.md).
- **Reference client:** [examples/contract_client.py](https://github.com/geosp/pandoc-mcp/blob/v0.2.0/examples/contract_client.py) drives every workflow with no LLM: exact-name `search_tools`, direct or proxied calls, `jsonschema` checks, branching on `error.code`.

What the adapter can rely on:

- **Discovery:** dynamic by default (`search_tools` → `call_tool`); eager mode (`MCP_TOOL_DISCOVERY=eager`) lists the five tools. Schemas and results are the same in both modes.
- **Replies:** all five tools advertise an `outputSchema`, open to keys a later release adds; ignore unknown keys. Read the document from `content[1]` when `inline_content` is `text` or `resource`; when it's `none`, fetch `url` (`not_inline_reason` says why).
- **Errors:** branch on `structuredContent.error.code`, never on text. Codes are only ever added; treat an unknown one as a generic failure. `output_validation_failed` means the tool ran but its reply broke its schema: don't retry blindly.
- **Ingestion:** `output_format: "json"` returns Pandoc's own AST unchanged; check `pandoc-api-version` (`[1, 23, 1, 2]` with pandoc 3.12.1). Pandoc can't read PDF (`unsupported_format`), and layout and styles aren't in the AST.
- **Download URLs** work without the server token; treat them as shared secrets.
