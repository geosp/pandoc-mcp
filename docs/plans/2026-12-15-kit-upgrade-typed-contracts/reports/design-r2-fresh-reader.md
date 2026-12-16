<!-- Re-typed from the reviewer's hand-back: plan-tool save-report refused twice (expected words not found in the transcript result), as in round 1. -->

Review of /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/plan.md (read in full, no other files opened).

## From the Summary

pandoc-mcp upgrades from mcp-service-kit v0.1.0 to v0.4.0 and then gives its five tools typed, validated reply contracts so that mx-knowledge can call them programmatically without an LLM. It ships as one PR in two ordered phases: phase 01 pins the kit/FastMCP, makes dynamic discovery the default and tests both modes and transports (including that HTTP stays authenticated); phase 02 adds reply models (outputSchema + structuredContent), coded error envelopes, an `internal_error` code that hides exception text, removes capability URLs from logs, and adds an example client, generated docs and a v0.2.0 release. The main risk is that clients reading `tools/list` will only see the discovery tools; migration notes and `MCP_TOOL_DISCOVERY=eager` mitigate it. (Read alone, the Summary uses "dynamic discovery", "bootstrap instructions", "coded envelopes" and "capability URLs" before Terms defines them, but the gist is recoverable.)

## From the whole plan

The plan upgrades the shared server framework (the kit) to v0.4.0 because mx-knowledge#9 requires providers on that contract, locks FastMCP inside the kit's audited window, and adopts the kit's dynamic discovery (only `search_tools`/`call_tool`/`get_instructions` listed) as the default, keeping eager mode as an opt-in. On top of the kit's validator, every tool gets a pydantic reply model producing an explicit outputSchema and structuredContent, new `inline_content`/`not_inline_reason` fields say whether the document came back inline, and anticipated failures return stable error codes in an envelope while keeping today's messages. Unexpected faults become `internal_error` with no exception text, and the access log is switched off so upload tokens and document id+filename pairs stop leaking. It ends with an example no-LLM client, generated contract docs with a drift check, and a v0.2.0 minor release.

## How the existing system works, per this plan

pandoc-mcp is a FastMCP server on kit v0.1.0 that exposes five tools (convert, get document, list assets, create upload link, check upload) over stdio and Streamable HTTP, with HTTP protected by a bearer token (`PANDOC_MCP_TOKEN`). Every tool appears in `tools/list`; tools already return `structuredContent` but advertise no outputSchema, errors are plain text (FastMCP raises `ToolError`), and whether a document came back inline is only described in prose. Converted documents live in a store with `meta.json` and are downloadable via capability URLs (`/upload/<token>`, `/documents/<id>/<filename>`), which the uvicorn access log currently prints. `get_document()` with no id returns the latest document of any caller, and there is no CI.

## Summary vs plan

- Major (Summary, "Main risk"): The Summary says "Migration notes cover it", but no requirement, decision or Impact entry says where the migration notes live (README? CHANGELOG? docs/tool-contracts.md?) or what they must contain. The main risk's primary mitigation is an unbacked claim in the plan.
- Major (Summary, Phase 02 bullet): The Summary omits the compatibility guarantees that make "only the default is breaking" credible: existing structuredContent keys and text blocks are kept (R10), error messages equal today's text and FastMCP clients still raise `ToolError` (R12). A Summary-only reader can't tell whether coded errors/reply models are themselves breaking.
- Nit (Summary, Phase 02 bullet): R16 (verifying Pandoc's ingestion/publishing roles) is within "R9–R18" but not mentioned anywhere in the Summary.
- Nit (Summary, Phase 02 bullet): "Capability URLs leave the logs" covers the access log but not the upload log line losing its filename (R14/D11), nor that operators running `create_asgi_app()` under their own uvicorn must disable the access log themselves.
- Nit (Summary, "Main risk"): The rollout's need to tag the running image as `pandoc-mcp:0.1.0` before rebuilding (the only rollback path) is not hinted at.

## Sections I couldn't paraphrase

No findings — every section could be paraphrased; D7 came closest (see item 6).

## Unexplained project-specific terms

- Major (D7): "ScanScribe's `with tool_errors(tool) as call:` … `return finish(call, tool)`" — `tool_errors` and `finish` are never defined, nor is it said whether they are copied from scanscribe-mcp, imported from the kit, or written here, or which file holds them (`errors.py` is stated to be MCP-free, so not there).
- Major (R12, D8): Triggers for each error code (`local_paths_disabled`, `needs_http`, `input_file_not_found`, `duplicate_resource`, `limit_exceeded` vs `input_too_large`, etc.) are only in notes.md#d8; R12's acceptance ("Given each code's trigger") cannot be understood or checked from the plan.
- Nit (Summary/Why/Links): mx-knowledge and its "providers"/"rollout" are never described beyond being the consumer.
- Nit (R4): "names-not-paths" unexplained.
- Nit (R8): "sandbox" and "TeX confinement" are existing behaviors named but not described.
- Nit (R7): "the kit's warning" for `--no-auth` not stated.
- Nit (D12): "the kit's recipe" for an example client not described or linked.
- Nit (D8): "the admin's assets" and "caller-safe values" undefined (who is the admin, what counts as safe).
- Nit (D9/Rollout): "meta.json" and "the store" never described.
- Nit (Rollout step 1): "commands in the PR hand-off" unexplained.
- Nit (Phases table): Phase 01 is titled "progressive discovery", a third name for what Terms calls "dynamic" mode.

## Where the parts don't connect

- Major (R8 vs R15/D8): R8's second criterion runs "an upload-link flow and a download" over stdio as well as HTTP, while R15 restricts the upload flow and download to "over HTTP only" and D8 has a `needs_http` code. Either R8 means stdio returns the same `needs_http` result as in-memory, or the requirements conflict; the plan doesn't say.
- Major (D3 vs D15): D3 says "Only `bootstrap_instructions()` and `run_http_transport()` are overridden", but D15 makes `service_version` (a kit server property) read package metadata — apparently a third override/setting. One of the two statements needs adjusting.
- Major (Terms/Links vs Assumptions "migration"): The jump is 0.1.0 → 0.4.0, but the only cited migration source is CONTRACT.md's "migration from 0.3". Nothing says what changed between 0.1 and 0.3 or what code the upgrade itself requires; phase 01 has 13 tasks but R1–R8 describe almost only pins and tests.
- Major (R16): R16 has no stated goal — Why and Summary never motivate verifying Pandoc's roles, and Non-goals excludes "semantic processing". The reader can't tell why ingestion/publishing verification belongs in this change or whether it is just tests.
- Nit (R14 vs D11): R14 says "No log line may hold…", but D11 exempts operators running their own uvicorn ("documented"), so R14's "never" title doesn't hold in that deployment.
- Nit (R11/D6): "if not, why" only lists `not_requested`/`too_large`; the too-large example is binary-only, and it is unstated what happens for large text outputs or for `get_document` when `inline` doesn't apply.
- Nit (Assumptions bullet 2): "the schemas change nothing LLM clients see" overstates — outputSchema now appears in tool definitions and R11 adds new keys.
- Nit (Impact): `.env.example` and `docker-compose.yml` changes are listed but never tied to an R or D (presumably `MCP_TOOL_DISCOVERY`).
- Nit (R10): The empty-upload example uses an undefined `N` and doesn't say why this case is singled out.
- Nit (R7): "Given either mode" is ambiguous inside an HTTP/auth requirement (discovery mode or auth mode?); the stdio "needs no token" rule has no criterion.

## Readability

- Nit (D4): "run only on the default run" needed rereading; presumably means only when `--tool-discovery=dynamic`.
- Nit (D5): "builds structuredContent through it, so text blocks and embedded resources stay" needed rereading — the causal "so" is misplaced (they stay because tools keep returning `ToolResult`).
- Nit (D8): "its paths are the temporary work directory and the admin's assets" needed rereading to see it justifies exposing stderr.
- Nit (D2): "lock FastMCP at the top of the window" only clear after reading R2.
- Nit (D3): "Dynamic discovery stays the default" reads oddly, since it becomes the default in this change.
- Nit (Summary/What changes/Risks/Rollout step 3): the discovery-default break and its eager fallback are stated four times (acceptable, but wording varies).
- Nit (R14 criterion 3 / D11): "internal_error logs only the tool and the exception class" stated twice; R13 states the same for the reply text.
- Nit (D1 / Decision log): D1 content repeated nearly verbatim.
- Nit (Non-goals / D10): "No JSON AST tool or field" stated twice.
- Nit (R4): two rules (bootstrap text content; full text available in both modes).
- Nit (R9): three rules (object schema; every field typed and described; same schema in both listings).
- Nit (R14): three rules (token; id+filename; internal_error log line) — not in the accepted list.
- Nit (R16): two rules (ingestion; publishing).
- Sentences over 40 words: no findings (longest are R15's criterion and D8's code list, just under).

No Blockers. Already-decided items (line budget; multi-rule R7, R8, R10, R12, R13) were not raised again.
