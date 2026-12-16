Completion gate, checked item by item:

- [x] **#2 closed after successful verification.** mcp-service-kit pinned to `v0.4.0` (`a90a076`) with FastMCP `>=4.1.3,<4.3` (4.2.10); dynamic discovery by default and eager supported; startup instructions, auth (fail-closed HTTP, `--no-auth`, stdio), both transports, upload/download and text/binary conversions verified at the protocol level. Closed by #4.
- [x] **#1 closed after successful verification.** All five tools advertise typed output schemas, and every success validates in both modes; 15 stable error codes plus the kit's `output_validation_failed`; a no-LLM client tested on memory, Streamable HTTP and stdio in both modes; capability URLs kept out of the logs; Pandoc's ingestion and publishing roles tested. Closed by #4.
- [x] **Contract-capable provider tag published with migration and contract documentation.** [v0.2.0](https://github.com/geosp/pandoc-mcp/releases/tag/v0.2.0), with [docs/tool-contracts.md](https://github.com/geosp/pandoc-mcp/blob/v0.2.0/docs/tool-contracts.md) ("Migrating to 0.2.0") and the [CHANGELOG](https://github.com/geosp/pandoc-mcp/blob/v0.2.0/CHANGELOG.md).
- [x] **Tag provided to geosp/mx-knowledge#9** for live integration acceptance: <link to the comment on mx-knowledge#9>.

Delivery note: the owner chose to ship #2 and #1 in one PR (#4) instead of merging #2 first. The order held inside it: the kit upgrade (phase 01) passed its tests and its implementation review before the typed-contract work (phase 02) started from its committed result. The plan, design and implementation reviews, ADRs 0001–0003 and every verification run are in [docs/plans/2026-12-15-kit-upgrade-typed-contracts](https://github.com/geosp/pandoc-mcp/tree/v0.2.0/docs/plans/2026-12-15-kit-upgrade-typed-contracts). No kit defect was found, so nothing was filed upstream.

Closing the epic.
