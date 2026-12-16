---
status: accepted
date: 2026-12-15
supersedes: null
plan: docs/plans/2026-12-15-kit-upgrade-typed-contracts
---

# ADR-0001: Every tool has a typed, additive contract

## Context

pandoc-mcp is called by programs (mx-knowledge first) as well as by LLMs, so its replies and
failures must be readable without parsing display text. Before v0.2.0 no tool advertised an
`outputSchema` and every failure was text only. mcp-service-kit v0.4.0 validates typed tools'
output on the server, and its CONTRACT.md sets the error envelope. Returning the model itself
was rejected because a tool's `ToolResult` must also carry the document as a text block or an
embedded resource; per-tool error handlers and message parsing were rejected as fragile.

## Decision

We will give every tool a pydantic reply model in `replies.py`, advertise
`output_schema=output_schema(Model)` (open to added keys), build `structuredContent` only through
that model, and report failures the caller can act on as coded `ToolProblem`s mapped once, around
the whole tool body, by `results.tool_errors`/`finish`. Reply keys and error codes are only ever
added within a major version, and the contract tables in docs/tool-contracts.md are generated
from the models and `ERROR_CODES`.

## Consequences

- A new tool needs a reply model, `output_schema=`, the `tool_errors`/`finish` wrapper and coded
  errors; a new code needs an `ERROR_CODES` entry and a docs regeneration. Tests enforce all of
  this, including that the advertised schemas equal the generated docs.
- Clients may rely on keys and codes not disappearing; removing or redefining one is a major
  version.
- Because the advertised schema is open, the tests (not the schema) check that every returned
  key is named, and models forbid stray keys when building.
- Unexpected faults surface only as `internal_error` with the tool and exception class, so
  debugging relies on the logged stack frames (ADR-0002).
