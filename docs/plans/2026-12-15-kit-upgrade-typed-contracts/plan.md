---
title: Kit v0.4.0 upgrade and typed tool contracts
status: in-progress
created: 2026-12-15
updated: 2026-12-15
risk: rigorous
triggers: [migration, public-contract, security]
design_review: { status: passed, rounds: 2, last: 2026-12-15 }
approved: 2026-12-15
adr_review: null
---

# Kit v0.4.0 upgrade and typed tool contracts

## Summary

pandoc-mcp moves from mcp-service-kit v0.1.0 to v0.4.0 (#2). Its five tools then get typed,
validated contracts (#1), so mx-knowledge can pin a release and call them without an LLM. Both
ship in one PR as two ordered phases (D1).

- **Phase 01 (R1–R8):** pin the kit tag and FastMCP's window; dynamic discovery becomes the
  default. Both modes and transports are tested, HTTP auth included.
- **Phase 02 (R9–R18):** reply models give each tool an `outputSchema` and `structuredContent`;
  failures get coded envelopes; capability URLs leave the logs. Tests cover Pandoc's ingestion and
  publishing paths (R16); a no-LLM client, generated docs and v0.2.0 complete it.
- **Compatible otherwise:** successes keep their keys and text, and error text is unchanged. The
  discovery default is the only break: `MCP_TOOL_DISCOVERY=eager` restores the old catalog,
  migration notes cover it, and the old image is tagged for rollback.

```text
client ─ search_tools("convert_document") ─► entry {inputSchema, outputSchema}  (dynamic)
       ─ call_tool{name,args} / tools/call ─► tool ─► reply model ─► kit validator ─► result
                                                     └ coded error ─────────────────► isError + error.code
```

## Why

- mx-knowledge#9 pins providers on the kit's v0.4.0 contract; pandoc is next in the rollout.
- No tool advertises an `outputSchema`, errors are text only, and inline availability is only in
  prose (notes.md#audit). The access log prints upload tokens and document ids (notes.md#r14).
- #1 also asks to verify pandoc's two roles: normalizing DOCX/EPUB/HTML for ingestion, and
  publishing to PDF/DOCX/PPTX. That needs tests only (R16).

## What changes

- **BREAKING (clients):** dynamic discovery by default (R3; see Risks).
- The kit is pinned to `v0.4.0` and FastMCP to `>=4.1.3,<4.3` (R1, R2).
- Typed schemas, inline-availability fields and coded errors on all five tools (R9–R13).
- The access log is off (R14). New: an example client, contract docs, a CHANGELOG and v0.2.0.

### Non-goals

- No knowledge schema and no semantic processing (the JSON AST stays as it is, D10).
- No changes to the kit, mx-knowledge, other providers or Pandoc. Kit defects go upstream.
- No CI workflow (D14). The HTTP routes, the store format and the conversion logic stay as they are.

## Terms

- **kit**: mcp-service-kit, the shared FastMCP server framework this repo builds on.
- **the five tools**: `convert_document`, `get_document`, `list_assets`, `create_upload_link`, `check_upload`.
- **#1, #2, #3**: this repo's issues: typed contracts, the kit upgrade, and their epic.
- **references**: scanscribe-mcp and mx-transcription-mcp, two providers already on kit v0.4.0 (Links).
- **eager / dynamic mode**: `MCP_TOOL_DISCOVERY`. Eager lists every tool; dynamic (the default,
  which #2 calls "progressive discovery") lists only `search_tools`, `call_tool` and `get_instructions`.
- **direct / proxied call**: `tools/call` of the tool's name, or of `call_tool` with `{name, arguments}`.
- **bootstrap instructions**: the short initialize text in dynamic mode; `get_instructions` returns the full text.
- **`tool_search_max_results`**: the kit's setting for how many tools one `search_tools` call returns (default 5).
- **`service_version`**: the kit server property sent to clients as `serverInfo.version`.
- **reply model**: a pydantic model per tool reply, the source of its `outputSchema` and `structuredContent`.
- **error envelope**: `{"error": {"code", "message", "details"?}}` as the `structuredContent` of an `isError` result.
- **capability URL**: a URL whose unguessable part is the credential: `/upload/<token>`, `/documents/<id>/<filename>`.
- **in-image suite**: `pytest` inside the Docker image, the only place with pandoc, XeLaTeX and mmdc.
- **document block**: `content[1]` of a convert/get reply: the document as text or as an embedded resource.
- **impl-review**: the review of a finished phase's code against this plan, by reviewers with no prior context.
- **JSON AST**: Pandoc's `json` output format, which carries its own `pandoc-api-version`.
- **store**: the server's document store, `<output_dir>/<id>/<filename>` plus a `meta.json` of how it was made.
- **assets**: filters, defaults files, reference docs and templates the server's admin installs; tools name them, never paths ("names, not paths").
- **sandbox / TeX confinement**: pandoc's `--sandbox` (no reads of server files over HTTP), and TeX run with `openin_any=p`, `openout_any=p` and `shell_escape=f`.
- **caller-safe**: a value the caller sent or may see: limits, asset names, hints; never server paths or tokens.

## Requirements

### R1 · The kit is pinned to its v0.4.0 tag

The dependency and lockfile name mcp-service-kit at tag `v0.4.0` (commit a90a076), never a branch.
- **Given** a fresh clone, **when** `uv lock --check` runs, **then** it passes and `uv.lock` resolves the kit at `v0.4.0#a90a076`.

### R2 · FastMCP stays inside the kit's window

FastMCP must resolve within `>=4.1.3,<4.3`, the range the kit audits.
- **Given** the refreshed lock, **when** it is read, **then** fastmcp is a 4.1.x or 4.2.x release.

### R3 · Dynamic discovery is the default; eager stays available

By default the server advertises only the discovery tools. With `MCP_TOOL_DISCOVERY=eager` it advertises the five tools.
- **Given** default config, **when** a client lists tools, **then** it sees exactly `search_tools`, `call_tool` and `get_instructions`.
- **Given** eager mode, **when** a client lists tools, **then** it sees exactly the five pandoc tools.

### R4 · Bootstrap instructions keep the essentials visible

In dynamic mode, the initialize instructions must state the convert/upload workflow and the security rules. The full instructions must stay available.
- **Given** dynamic mode, **when** a client initializes, **then** the instructions name `get_instructions`, `inline=false`, upload links and check_upload, names-not-paths, never asking for the server token, and download URLs as shared secrets.
- **Given** either mode, **when** a client reads `get_instructions` (dynamic) or the initialize instructions (eager), **then** it gets the full instructions text.

### R5 · A proxied call returns what a direct call returns

For every tool, a proxied call yields the same `content`, `structuredContent` and `isError` as a direct call, for successes and for failures the tool raises. Values minted per call are normalized first: ids, URLs, upload ids and tokens, and the docx blob (compared by its `word/document.xml`).
- **Given** a DOCX conversion with an embedded resource, **when** it is called both ways, **then** the normalized results are equal.
- **Given** a call that fails inside the tool, **when** it is called both ways, **then** both are `isError` with equal content.

### R6 · Exact-name search finds every tool

A `search_tools` query equal to a tool's name returns that tool first.
- **Given** `tool_search_max_results=1`, **when** each of the five names is searched, **then** the single result is that tool.

### R7 · HTTP stays authenticated and fails closed

HTTP serves `/mcp`, discovery tools included, only with the bearer token, unless `--no-auth` is explicit. stdio needs no token.
- **Given** HTTP with auth enabled and no `PANDOC_MCP_TOKEN`, **when** the server starts, **then** it refuses with a configuration error.
- **Given** either discovery mode, **when** `/mcp` is called with no token or a wrong token, **then** it answers 401, including for `search_tools`.
- **Given** `--no-auth`, **when** the server starts over HTTP, **then** it serves without a token and logs the kit's "Authentication is disabled" warning.
- **Given** stdio and no token configured, **when** a client connects, **then** it can list and call tools.

### R8 · Existing behavior is unchanged in both modes and transports

Every pre-existing behavior holds in both modes: conversions, assets, uploads, sandbox, TeX confinement, timeouts and limits.
- **Given** the in-image suite, **when** it runs in eager and in dynamic mode, **then** every test passes in both.
- **Given** stdio and Streamable HTTP, **when** a text and a binary conversion run, **then** each gives the same result as in-memory.
- **Given** Streamable HTTP, **when** an upload-link flow and a download run, **then** they behave as today; on stdio, `create_upload_link` still refuses.

### R9 · Every tool advertises a typed output schema

All five tools declare an object `outputSchema`; every field has a description and a JSON Schema type (`type`, `anyOf` or `$ref`). The schema is the same in `tools/list` and `search_tools`.
- **Given** each mode, **when** a client fetches a tool's contract, **then** it gets the same `outputSchema`, which names every field the tool returns.

### R10 · Successes keep their keys and text, and validate

Every successful reply keeps each `structuredContent` key and meaning it has today, plus today's text blocks; new keys only add. It validates against the tool's schema.
- **Given** any success, in either mode, over any transport, **when** it is validated with `jsonschema`, **then** it passes.
- **Given** an empty upload, **when** check_upload runs, **then** its structured content is still `{"files": [], "remaining": <max_files>, "expired": false}`.

### R11 · Inline availability is explicit

`convert_document` and `get_document` replies state whether the document came back inline as text, as an embedded resource, or not at all, and if not, why.
- **Given** `inline=false`, **when** a conversion succeeds, **then** `inline_content` is `none` and `not_inline_reason` is `not_requested`.
- **Given** a binary output above `PANDOC_MCP_MAX_INLINE_BYTES`, **when** it succeeds, **then** `inline_content` is `none` and `not_inline_reason` is `too_large`.
- **Given** a DOCX output within the limits, **when** it succeeds, **then** `inline_content` is `resource` and `content[1]` is that embedded resource.

### R12 · Anticipated failures carry a stable code

Every failure the server anticipates returns `isError` with an error envelope. The code comes from the set in D8, whose triggers notes.md#d8 lists, and the message equals today's text.
- **Given** each code's trigger, **when** it is called directly and proxied, **then** both return that code and equal envelopes.
- **Given** a FastMCP client, **when** such a failure returns, **then** it still raises `ToolError` with today's message.

### R13 · Unexpected faults report `internal_error` without their text

An unexpected exception in a tool returns code `internal_error`, with text that names only the tool and the exception class.
- **Given** a tool body that raises `OSError("/data/x")`, **when** it is called, **then** the result is `internal_error` and no path appears in it.

### R14 · Capability URLs never reach the logs

No log line the server writes when run as `pandoc-mcp` may hold an upload token, or a document id together with its filename.
- **Given** the HTTP server, **when** a client fetches `/upload/<token>` and `/documents/<id>/<name>`, **then** the container's logs contain neither path.
- **Given** an upload through a link, **when** it is stored, **then** its log line holds the id and size but not the filename.
- **Given** an `internal_error` raised with a stored file's path in its message, **when** it is logged, **then** the log holds the tool, the class and stack frames but not the message.

### R15 · A program can drive every workflow without an LLM

The example client reads only `isError`, `structuredContent`, schemas and the document block. It never reads display text.
- **Given** stdio or HTTP in either mode, **when** the client runs, **then** it validates conversions (text, binary, `inline=false`), get_document, list_assets and the error codes, and, over HTTP only, the upload flow and a download by URL.

### R16 · Pandoc's two roles are verified

Ingestion and publishing conversions must work and produce their documented formats.
- **Given** DOCX, EPUB and HTML input, **when** each is converted to `gfm` and to `json`, **then** the markdown keeps the text and the JSON carries `pandoc-api-version`.
- **Given** markdown, **when** it is converted to PDF, DOCX and PPTX, **then** each output is a valid file of that type.

### R17 · Contract docs are generated and cannot drift

The reply-field and error-code tables in `docs/tool-contracts.md` come from the models and the code set.
- **Given** a model change without regeneration, **when** the suite runs, **then** the drift test fails.
- **Given** the release, **when** a client author reads `docs/tool-contracts.md`, **then** a "Migrating to 0.2.0" section gives the discovery change, the new fields and codes, and rollback.

### R18 · serverInfo names the release

`serverInfo.version` equals the package version, 0.2.0.
- **Given** a connected client, **when** it reads the server info, **then** the version is `0.2.0`.

## Decisions

### D1 · One PR, two phases in order
Owner decision: #2 and #1 ship in one PR. Phase 02 starts only after phase 01's tests and
impl-review pass, and builds on its commits. Rejected: the issues' merge-#2-first sequence.

### D2 · Pin the kit by tag; lock the newest FastMCP the kit allows
Declare `mcp-service-kit @ git+…@v0.4.0` (today's direct-reference style) and
`fastmcp>=4.1.3,<4.3`, then lock the highest allowed release (4.2.10). The kit names 4.2.8 as
passing, and "CI runs the highest allowed versions on every kit change and weekly" (CONTRACT.md).
If 4.2.10 fails the suite, lock 4.2.8. Rejected: `main` (unpinned); keeping 4.1.3 (stale);
`[tool.uv.sources]` (churn). Details: notes.md#d2

### D3 · Reuse the kit; add only two hook overrides
Search, exact-name ranking and output validation come from the kit as they are. The server adds
overrides of `bootstrap_instructions()` and `run_http_transport()`, and changes its existing
`service_version` (D15). Dynamic discovery becomes the default because #2 requires it. Rejected:
local search or validation code (CONTRACT.md and the issues forbid it); defaulting to eager (#2
rules it out). What each kit release from 0.2 to 0.4 needs here: notes.md#kit-changes

### D4 · Tests choose the mode by option, not environment
A `--tool-discovery` pytest option (default `dynamic`) sets the mode of every ordinary test
server, and the suite runs once per mode. The protocol tests instead pin their mode as a parameter
(2 modes × memory, Streamable HTTP over ASGI, stdio) and run only in the `dynamic` pass. Rejected:
`MCP_TOOL_DISCOVERY` from the shell, which leaks into tests. Details: notes.md#d4

### D5 · Reply models give an explicit `output_schema`; tools keep returning `ToolResult`
`replies.py` holds one model per reply; each tool builds `structuredContent` through it. Because the
tool still returns a `ToolResult`, text blocks and embedded resources stay. Models forbid unknown
keys when building, but the advertised schema stays open to added keys, so a later field is
additive for clients holding this schema. Rejected: returning the model (it drops the document
block); dict schemas; closed advertised schemas (every new field would break clients). Details: notes.md#d5

### D6 · Inline availability as two fields
`inline_content` (`text` | `resource` | `none`) and `not_inline_reason` (`not_requested` |
`too_large` | `null`), on convert_document and get_document, which both take `inline`. `too_large`
covers text above `max_inline_chars` and binaries above `max_inline_bytes`. Rejected: one enum that
mixes what with why; reusing the `inline` input name.

### D7 · Coded exceptions, mapped once around the whole tool body
`errors.py` (MCP-free) defines `ToolProblem(ValueError)`, which carries a `code` and optional
`details`. `results.py`'s existing `tool_errors` is rewritten, and a new `finish` added, in
ScanScribe's shape: each tool's whole body runs inside `with tool_errors(tool) as call:`, then
`return finish(call, tool)` *returns* the error result, because a raised `ToolError` can't carry
`structuredContent`. Uncoded `ValueError`s keep today's text as `invalid_arguments`. Rejected:
a decorator (it hides the signature FastMCP reads); per-tool handlers; parsing messages.
Details: notes.md#d7

### D8 · The error-code set
`invalid_arguments`, `unsupported_format`, `input_too_large`, `limit_exceeded`,
`document_not_found`, `asset_not_found`, `duplicate_resource`, `local_paths_disabled`,
`input_file_not_found`, `local_path_error`, `needs_http`, `unknown_upload`, `conversion_failed`,
`conversion_timeout` and `internal_error`, plus the kit's `output_validation_failed`. Codes are
only ever added, and `details` holds only caller-safe values. `conversion_failed` keeps today's
message with pandoc's stderr, because the caller needs it to fix the input. The only paths in it
are the temporary work directory and installed assets, never stored documents. Rejected: one generic code (nothing to branch on); a code per
message (it churns with wording); hiding stderr (it breaks fixing the input). Details: notes.md#d8

### D9 · `get_document.metadata` is typed but open
Known `meta.json` keys are typed `X | None` and optional, unknown keys are allowed, and metadata
dumps with `exclude_unset`, so it shows exactly the stored keys. Rejected: a closed model (one
unexpected key would fail the read); non-null types (uploads store `format: null`).

### D10 · The JSON AST is documented, not wrapped
`output_format: "json"` already returns the AST, inline as text or by URL, and the AST names its
`pandoc-api-version` ([1,23,1,2] on pandoc 3.12.1). Rejected: a dedicated tool or field, which
#1 itself calls redundant.

### D11 · Access log off; no id+filename log pairs
`run_http_transport` passes `uvicorn_config={"access_log": False}`, as both references do, and the
upload log line drops the filename. `internal_error` logs the tool, the exception class and the
stack frames (file, line, code), never the exception message (notes.md#d7). An
operator running `create_asgi_app()` under their own uvicorn must turn the access log off themselves
(documented). Rejected: a redacting log filter (fragile); a kit change (the hook exists).

### D12 · Example client in `examples/`, run by tests and live
`examples/contract_client.py` follows the kit's recipe for pandoc's workflows. Tests run it on
3 transports × 2 modes, and it runs once against the built container. Rejected: a `docs/demos/`
tree, which the repo doesn't have.

### D13 · Generated contract tables
`scripts/gen_contract_docs.py` writes marked tables in `docs/tool-contracts.md` from the models
and the code set; `--check` runs in the suite. Rejected: hand-written tables (they drift).

### D14 · "CI passes" means recorded runs
#2's acceptance criteria say "CI passes", but the repo has no CI. Owner decision: add none. The
PR records the in-image suite in both modes, plus `ruff check`, `uv lock --check` and the docs
`--check`. Rejected: a new workflow (project setup).

### D15 · Release v0.2.0, version from package metadata
Owner decision: v0.2.0, a minor bump for the discovery-default break. `service_version` reads
`importlib.metadata.version("pandoc-mcp")`. Rejected: a hard-coded string (drifts); v1.0.0.

## Assumptions

- Triggers: `migration` (the jump and the discovery default), `public-contract` (schemas and
  codes) and `security` (auth on the discovery tools, error text, capability URLs in logs).
  `architecture` doesn't apply: the layers in ARCHITECTURE.md stay as they are.
- `structuredContent` is already sent today, so LLM clients see only the added schema and fields.
- `CHANGELOG.md` is release content, not the project setup the owner excluded.
- The access log needs only a kit hook, so it is not a kit defect to report upstream.

## Risks

- A client reads `tools/list` and finds no pandoc tools → migration notes, eager mode, minor bump.
- A reply drifts from its model and the call fails as `internal_error` (or, if built outside the
  model, the kit's `output_validation_failed`) → the model is the only producer, and every path
  is tested in both modes.
- FastMCP 4.2.10 breaks a kit internal → the in-image suite fails first; lock 4.2.8.
- Pre-existing and unchanged: `get_document()` with no id returns the latest document of any
  caller. One bearer token means one principal.

## Rollout & rollback

1. The owner merges, tags `v0.2.0` and publishes the release, using the commands drafted alongside the PR.
2. Before rebuilding, unless `pandoc-mcp:0.1.0` already exists, the operator tags the image the
   running container uses: `docker tag $(docker inspect -f '{{.Image}}' <container>) pandoc-mcp:0.1.0`.
3. If any client still reads `tools/list`, the operator sets `MCP_TOOL_DISCOVERY=eager` in `.env`
   first. Then rebuild and restart while idle, because a restart drops open upload links and
   in-flight conversions. The store and `meta.json` are unchanged, so there is no data step.
4. Consumers pin v0.2.0 and use `search_tools` → `call_tool`; then the operator may drop eager mode.
5. Rollback: set eager mode on v0.2.0 if only discovery hurts. If a consumer already relies on the
   schemas or codes, roll it back first. Then run
   `docker tag pandoc-mcp:0.1.0 pandoc-mcp:latest && docker compose up -d --no-build`.

## Open questions

- None

## Impact

- Packages / directories: `pyproject.toml`, `uv.lock`, `src/pandoc_mcp/` (new `replies.py` and
  `errors.py`), `tests/`, `examples/`, `scripts/`, `docs/`, README, CHANGELOG, and
  `.env.example`/`docker-compose.yml` (which pass `MCP_TOOL_DISCOVERY`, R3).
- Data: none. Jobs / APIs: the MCP tools at `/mcp` and stdio; only the routes' logging changes.

## Links

- geosp/pandoc-mcp#2, #1 and #3: the kit upgrade (phase 01), typed contracts (phase 02), and the
  epic whose gate is both issues closed plus a tag handed to mx-knowledge#9.
- [Kit CONTRACT.md v0.4.0](https://github.com/geosp/mcp-service-kit/blob/v0.4.0/docs/CONTRACT.md):
  the wire contract, the error envelope, and migration from 0.3.
- geosp/scanscribe-mcp#18 (PR #20) and geosp/mx-transcription-mcp#1 (PR #2): the finished
  references, with reply models, `output_schema=`, coded errors and generated docs.

## Phases

Each phase's tasks are in `phases/` next to this file: [01](phases/01-kit-upgrade.md) delivers
R1–R8 and [02](phases/02-typed-contracts.md) delivers R9–R18.

| Phase | Title | Status | Tasks |
| --- | --- | --- | --- |
| 01 | Kit v0.4.0 upgrade and progressive discovery (#2) | done | 13/13 |
| 02 | Typed tool contracts and v0.2.0 (#1) | impl-reviewed | 18/18 |

## Decision log

- 2026-12-15 · D1: the owner chose one PR with two ordered phases over the issues' and the epic's
  merge-#2-first sequence. Phase 02 starts only after phase 01 passes its tests and impl-review.
- 2026-12-15 · Phase 01 task 4.1: the owner chose to mount only existing folders in the in-image
  test command. Phase 01 mounts `src`, `tests` and `docs`; phase 02 tasks 6.1 and 6.2 add
  `examples` and `scripts` (notes.md#in-image-test-command). No requirement or decision changed.
- 2026-12-15 · Phase 01 impl-review I2: the in-image test command builds `pandoc-mcp:test`, not
  `latest`, so test runs never replace the image compose deploys or the rollback tag's source.
- 2026-12-15 · Phase 02 impl-review (D5, D7, R11, R14 mechanics; no requirement changed):
  `output_schema()` inlines `$ref`s as FastMCP sends them (I50); only the runner's
  `ConversionTimeout` is `conversion_timeout`, any other `TimeoutError` `internal_error` (I45);
  get_document decides text by the writing format as convert does (I73); FastMCP's DEBUG
  argument log is pinned at INFO (I74). notes.md#d5, #d7 and #d8 say how.
