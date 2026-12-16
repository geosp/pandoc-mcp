<!-- Re-typed from the reviewer's hand-back: plan-tool save-report refused twice (expected words not found in the transcript result). -->

File read: /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/plan.md (304 lines). Pass 1 read lines 1-40 (Summary ends at line 34); pass 2 read the whole file. No other files were opened.

## From the Summary

pandoc-mcp upgrades its shared framework (mcp-service-kit) from 0.1.0 to 0.4.0, then gives its five tools machine-readable output schemas and error codes so another system (mx-knowledge) can pin a release and call the tools from plain code without an LLM in the loop. The work ships as one PR in two ordered phases: first the upgrade with "dynamic discovery" as the new default, then the typed contracts, log cleanup, an example client, docs and release v0.2.0. The main risk is that dynamic discovery hides the real tools from `tools/list`, so existing clients that read that list will break unless they switch to the discovery tools or set `MCP_TOOL_DISCOVERY=eager`.

## From the whole plan

The plan pins the kit to the v0.4.0 tag and FastMCP to 4.1.3–<4.3 (locking 4.2.10), makes the server advertise only three discovery tools (`search_tools`, `call_tool`, `get_instructions`) by default with an "eager" setting to restore the full list, and gives every tool a pydantic reply model that produces both its `outputSchema` and its `structuredContent`, including two new fields saying whether and why the document did or didn't come back inline. Anticipated failures return a coded error envelope from a fixed code set, unexpected faults return `internal_error` with no internal detail, and the HTTP access log is turned off so upload tokens and document URLs stop being logged. It adds a no-LLM example client, generated contract tables with a drift check, and release v0.2.0 with the version read from package metadata. The motivation is giving mx-knowledge#9 a stable, versioned contract and closing a security gap where secrets appear in logs.

## How the existing system works, per this plan

pandoc-mcp is a FastMCP server on mcp-service-kit v0.1.0 exposing five tools over stdio and Streamable HTTP; HTTP requires a bearer token (`PANDOC_MCP_TOKEN`) unless `--no-auth` is given, and every tool appears in `tools/list`. Tools convert documents with Pandoc (which only runs inside the Docker image, along with XeLaTeX and mmdc), store results with a `meta.json`, and return documents either inline (as text or an embedded resource) or as a download URL `/documents/<id>/<filename>`; files arrive via short-lived upload links `/upload/<token>` checked by `check_upload`. Replies already include `structuredContent` but declare no `outputSchema`, errors are plain text raised as `ToolError`, whether a document came back inline is only stated in prose, and the access log prints upload tokens and document ids. `get_document()` with no id returns the latest document from any caller.

## Summary vs plan

- Major · Summary / R7: The Summary omits the security work in phase 01: that HTTP must stay authenticated and fail closed, including for the new discovery tools (R7, plus the `security` trigger). A Summary reader sees only "test both modes on both transports."
- Major · Summary / R13: The Summary omits a behavior change: unexpected faults will no longer return their exception text (only tool name and exception class). That changes what clients see on failure.
- Major · Summary / Phases: The Summary is the only place that assigns work to phases, and it is partial; e.g., it puts log scrubbing in phase 02, but D3 lists the `run_http_transport()` override (which disables the access log, D11) alongside the phase-01 `bootstrap_instructions()` override. R1–R18 are never mapped to phases.
- Nit · Summary / D4, D12, R8: Summary says "both transports," but D4/D12 test three (memory, Streamable HTTP over ASGI, stdio).
- Nit · Summary: says release v0.2.0 but not that it is a minor bump for a breaking change (D15), a deliberate choice a reader would want to see early.
- Nit · Summary: "impl-review" used without explanation (also D1 and Decision log).

## Sections I couldn't paraphrase (Blockers)

No findings. Every section could be paraphrased; the gaps below are about detail and executability, not meaning.

## Unexplained project-specific terms

- Major · R3, R9, R12, Summary: "the five tools" are never listed. I can piece together four (`convert_document`, `get_document`, `check_upload`, `list_assets`); the fifth (presumably the one that creates upload links) is never named.
- Major · R12 / D8: What triggers each error code is not given. The plan never says which current failure maps to `needs_http`, `duplicate_resource`, `local_paths_disabled`, `limit_exceeded` vs `input_too_large`, etc.; it's deferred to notes.md#d8.
- Nit · D1, Summary: "impl-review" undefined.
- Nit · R15: "the document block" undefined (presumably the text/embedded-resource content item).
- Nit · R4: "names-not-paths", "the server token", "upload links and check_upload" used as known concepts.
- Nit · R8: "sandbox" and "TeX confinement" are existing behaviors never described.
- Nit · R6: `tool_search_max_results` setting not introduced; unclear whose setting (kit or pandoc).
- Nit · R7: "the kit's warning" not described.
- Nit · R11: `inline` input parameter and `PANDOC_MCP_MAX_INLINE_BYTES` assumed known.
- Nit · D7: `results.tool_errors` not explained (exists already? decorator, context manager, function?).
- Nit · D12: "the kit's recipe" not explained.
- Nit · D11: "both references" only resolvable via Links (scanscribe-mcp, mx-transcription-mcp).
- Nit · D15: `service_version` not explained.
- Nit · Frontmatter: `risk: rigorous` / `triggers` vocabulary not explained.
- Nit · Summary/Why/D1: "#1", "#2", "mx-knowledge" only explained in Links at the bottom.
- Nit · D2: "today's direct-reference style" not explained.

## Where the parts don't connect

- Major · Why, D2, D4, D5, D8: Key rationale is deferred to notes.md (#audit, #r14, #d2, #d4, #d5, #d8). D8 is the most serious: R12 tests "each code's trigger," but the triggers exist only in the notes.
- Major · Assumptions (conversion_failed) vs R13 / security trigger: `conversion_failed` keeps Pandoc's stderr in the message, while R13 strips paths from unexpected faults to avoid leaking details. Pandoc stderr can contain server paths; the plan doesn't resolve or acknowledge the tension.
- Major · R14 vs D11 vs Why: Why says the access log prints upload tokens and document ids; R14 forbids "a document id together with its filename"; D11 removes the filename from "the upload log line," but it is not obvious that an upload log line is where document ids appear. The R14 test checks only the two URL paths, so the broader "no log line" rule has no check of its own.
- Major · Phases: The table gives task counts (12, 17), but the tasks and phase documents are not in this file and their location is not given. The plan cannot be executed from this document alone.
- Major · D2 / R2 / Assumptions / Risks: The kit "names" FastMCP 4.2.8 but its CI "tests the highest allowed"; the plan locks 4.2.10 and falls back to 4.2.8 if broken. Whether 4.2.10 is actually covered by the kit's audit depends on notes.md#d2.
- Nit · D14: Redefines "CI passes," but no requirement in this plan uses that phrase; it comes from the issues, which are not quoted.
- Nit · Assumptions: "CHANGELOG.md is release content, not project setup" answers an unstated rule about not changing project setup (only implied by D14).
- Nit · R8: "the same result as in-memory" relies on the in-memory test transport, which isn't introduced until D4.
- Nit · Rollout step 1: "The commands are drafted, not run": drafted where?
- Nit · R10 / R11: R10 says success replies keep today's keys; R11 adds new keys (`inline_content`, `not_inline_reason`). Compatible only if "keep" means "keep and may add," which isn't stated.

## Readability

- Nit · Summary phase 02 bullet: "add reply models, the source of each `outputSchema` and `structuredContent`, plus coded error envelopes" needed rereading; the appositive reads like a list item.
- Nit · R4 first Given (~40 words): one sentence carrying six rules for the instructions text.
- Nit · R4 second Given: "get_instructions (dynamic) or the initialize instructions (eager)" needed rereading.
- Nit · R15 Given (~40 words): lists every workflow in one clause.
- Nit · Assumptions last bullet: "Overriding run_http_transport uses a kit hook, so the access log is not a kit defect" needed rereading; it only makes sense next to the Non-goal "Kit defects go upstream."
- Nit · D1 / Summary / Decision log: the one-PR, ordered-phases decision is stated three times in near-identical words.
- Nit · Summary / What changes / Risks / Rollout: the discovery-default break and its eager-mode mitigation are restated four times.
- Nit · R7: more than one rule (auth required on HTTP; fail closed at startup; 401 on discovery tools; `--no-auth` escape; stdio needs no token).
- Nit · R8: more than one rule (suite passes in both modes; protocol flows match in-memory across transports).
- Nit · R10: two rules (keys/text preserved; replies validate against schema).
- Nit · R12: two rules (code from the set; message unchanged), plus a third in the second Given (FastMCP still raises `ToolError`).
- Nit · R13: two rules (code `internal_error`; text limited to tool name and exception class).
- Nit · D8: two policies in one sentence (codes only ever added; `details` holds only caller-safe values).
