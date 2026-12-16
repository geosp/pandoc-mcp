---
status: accepted
date: 2026-12-15
supersedes: null
plan: docs/plans/2026-12-15-kit-upgrade-typed-contracts
---

# ADR-0003: Pandoc's JSON AST is returned as-is; no knowledge schema here

## Context

mx-knowledge ingests documents through pandoc-mcp, and #1 asked whether structured document
content needs its own contract. Pandoc already writes its document model as JSON
(`output_format: "json"`), versioned by `pandoc-api-version`. Wrapping it in a dedicated tool,
field or canonical knowledge schema would duplicate Pandoc's model, tie this server to one
consumer's needs, and turn a conversion service into a semantic one; #1 itself rules that out.

## Decision

We will expose Pandoc's JSON AST exactly as Pandoc writes it, through ordinary conversion, and
document its version and fidelity limits; pandoc-mcp will not define a canonical knowledge schema
or do semantic processing.

## Consequences

- Consumers parse Pandoc's AST and check `pandoc-api-version`; a Pandoc upgrade can change the
  AST's shape, which belongs in the release notes.
- Structure Pandoc doesn't model (page layout, styles, cell types, formulas) is not available,
  and no tool will add it.
- Semantic or domain schemas live with consumers such as mx-knowledge, not in this provider.
