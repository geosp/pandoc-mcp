---
status: accepted
date: 2026-12-15
supersedes: null
plan: docs/plans/2026-12-15-kit-upgrade-typed-contracts
---

# ADR-0002: Capability URLs never reach the logs

## Context

Download URLs (`/documents/<id>/<filename>`) and upload links (`/upload/<token>`) carry their
credential in the path: anyone holding one can fetch or upload without the server token. Logs are
read by more people, and kept longer, than those URLs are meant for. Before v0.2.0 uvicorn's access
log printed both, the upload log line paired an id with its filename, and at DEBUG the runner's
command line and FastMCP's call-argument log could do the same. A log filter that redacts URLs was
rejected as fragile; the kit already offers the hooks needed.

## Decision

We will keep every capability URL, and every document id together with its filename, out of
every log line the server writes as `pandoc-mcp`, at any level: uvicorn's access log is off, the
server's own lines log ids, sizes and kinds but never filenames or paths, `internal_error` logs
only the tool, the exception class and stack frames, and FastMCP's call-argument logger is held
at INFO.

## Consequences

- New log lines must not include a stored filename, a store path, an `input_path`, or a raw
  exception message that could hold one; tests check the server's lines at DEBUG.
- Debugging loses the access log and exception messages; stack frames and ids remain.
- Operators who serve `create_asgi_app()` under their own uvicorn must turn its access log off
  (documented in the README).
- Known residual: a download racing a purge can still make Starlette log the stored path; it was
  accepted because the document is already gone.
