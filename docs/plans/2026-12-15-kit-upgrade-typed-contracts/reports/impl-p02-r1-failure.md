## Phase 02 impl-review (failure lens): diff eed0d7d..HEAD

I found 2 Majors and 9 Nits. I read the code and reasoned about it but ran no tests or builds. I ran one throwaway `python3 -c` command, which wrote nothing, to confirm how Python builds `TimeoutError`.

**What I traced, in order:**
- **convert_document:** `_purge_if_due`, then `_read_input` and `_read_resources` (sync reads), then a temp dir. Then `await runner.run` (the pandoc subprocess), then reading the output. Then `store.save` (mkdir, write the file, write meta.json), a log line, `_write_local`, then `document_result` and `finish`.
- **check_upload:** the poll loop that awaits `asyncio.sleep`.
- **The upload POST route:** `await file.read()`, then store and record each file in a loop with no awaits.
- **The download route:** `FileResponse` stat and open, which run after the handler returns.
- **examples/contract_client.py and scripts/gen_contract_docs.py.**

Helpers I read and relied on:
- **Kit output validator:** it skips `is_error` results (mcp_service_kit/validation.py:156-157) and logs nothing.
- **Kit `run_http_transport`:** the same as the override apart from `uvicorn_config` (mcp_service_kit/server.py:339-354).
- **FastMCP:** merges `uvicorn_config` into `uvicorn.Config` (fastmcp/server/mixins/transport.py:400-407).
- **Starlette `FileResponse`:** raises `RuntimeError(f"File at path {self.path} does not exist.")` (starlette/responses.py:358).
- **pathlib `Path.is_file`:** re-raises any OSError outside `_ignore_error` (ENOENT, ENOTDIR, EBADF, ELOOP), so EACCES propagates.
- **Runner:** kills pandoc on cancellation and re-raises (runner.py:161-163).

Cancellation is handled correctly. `tool_errors` catches only `Exception`, so a `CancelledError` during check_upload's sleep or during `runner.run` propagates, and the runner kills pandoc. `test_cancellation_is_not_caught` covers it.

---

### Major 1: A filesystem timeout becomes `conversion_timeout` and leaks the stored path to the caller (R13, R14, D7)
- **Location:** /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/results.py:75-77
  ```python
  if isinstance(e, TimeoutError):
      return error_result("conversion_timeout", f"{e}. Try a smaller document or a simpler output format.")
  ```
- **Cause:** `TimeoutError` is a subclass of `OSError`. Python turns any `OSError` with errno ETIMEDOUT into a `TimeoutError` automatically. I confirmed it: `OSError(errno.ETIMEDOUT, 'Connection timed out', '/data/output/0123/report.docx')` is a `TimeoutError`, and its text is `[Errno 110] Connection timed out: '/data/output/0123/report.docx'`.
- **Scenario:** the output directory is on a soft-mounted NFS or SMB share. `get_document` reaches `stored.path.read_bytes()` (pandoc_service.py:272), or `store.save` in convert, and the operation times out.
- **Wrong outcome:**
  - The caller gets `conversion_timeout` with the server path (`<output_dir>/<id>/<filename>`) in `message` and in `content[0]`. R13 requires `internal_error` with no path.
  - The caller is told to "try a smaller document" and retries pointlessly.
  - Nothing is logged, so the operator never sees the fault.
- **Why it happens:** D7's table literally says "`TimeoutError` → `conversion_timeout`", but only the runner's timeout is meant (runner.py:160, raised with `errno` None).
- **Suggested fix:** have the runner raise a dedicated exception, or check `e.errno is None`.
- **Test that exposes it:** in test_units, raise `OSError(errno.ETIMEDOUT, "Connection timed out", "/data/<id>/x.docx")` inside `tool_errors("get_document")`. Expect `internal_error`, the path absent from the result, and a log line.

### Major 2: A permission error on `input_path`/`output_path` returns `internal_error`, not `local_path_error` (R12, D8)
- **Location:** /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/pandoc_service.py:286-287 (`if not path.is_file():`) and :310-311 (`if path.is_dir():`). Both run before the new `try/except OSError` blocks.
- **Cause:** `Path.is_file()`/`is_dir()` re-raise EACCES; they swallow only ENOENT, ENOTDIR, EBADF and ELOOP.
- **Scenario:** a stdio server running as a non-root user.
  - `input_path="/root/notes.md"`, with /root at mode 0700. `is_file()` raises `PermissionError` outside the guard, so the result is `internal_error` ("convert_document failed (PermissionError)") and a traceback is logged as a server fault.
  - `output_path` under a mode-0 directory behaves the same way, and it fails after the document has already been stored.
- **Why it's wrong:** D8 says `local_path_error` covers "an OSError (permission, is-a-directory, …) on the caller's `input_path` or `output_path`".
- **Why the tests miss it:**
  - test_units.py:219 uses a mode-0 *file*. Only its read happens inside the `try`, and that row is skipped as root.
  - The write row (:225) and the protocol case `_file_as_folder` (test_protocol.py:370) hit ENOTDIR, which `is_dir()` ignores.
  - The in-image suite runs as `--user 0`, and root bypasses EACCES, so it cannot expose this at all.
- **Test that exposes it:** a local non-root run that calls `_read_input` with a path inside a chmod-0 directory, and `_write_local` likewise. Expect `local_path_error` from both.

---

### Nits
- **pandoc_service.py:200-211, conversion stored but reported as failed (R12, D8):** `store.save` persists the document, then `_write_local` can return `local_path_error`, or `document_result` can return `internal_error`. The caller gets an error with no id, and a retry stores a second copy. This contradicts notes.md#audit ("A conversion is atomic: one input, one stored output or an error"). I rated it a Nit because it is stdio-only, `get_document()` with no id returns the latest document on a single-caller stdio server, and retention purges it.
- **starlette/responses.py:358 via service.py:113, file path in the logs (R14):** if a purge in a concurrent convert (`_purge_if_due`) removes an expiring document between the download handler and `FileResponse`'s threaded stat or open, uvicorn logs "Exception in ASGI application" with `<output_dir>/<id>/<filename>`. That is an id plus a filename in the log, which R14 forbids. The access log setting doesn't affect it. I rated it a Nit because the document is already gone when this happens, and the only other trigger is a permission misconfiguration on the store.
- **replies.py:58 `DocumentMetadata`, strict types for known keys (D9):** a meta.json whose known key has another type makes `get_document` return `internal_error` for an existing document. Examples are a hand-edited file, or a file written by a later release and read after rolling back to 0.2.0 (for instance `mermaid: "yes"` or `filters: [{…}]`). D9's openness covers unknown keys only. I rated it a Nit because no current writer produces such files.
- **results.py:65, `assert` under `-O`:** under `python -O` the `assert call.result is not None` is stripped, so a tool body that never sets `result` returns `None` to FastMCP instead of failing loudly. I rated it a Nit because no current tool does this.
- **documents.py:58-67, non-atomic save (outside the diff):** `store.save` writes with no temp file and rename. A crash mid-write leaves a truncated document that `get_document()` (via latest), the download route and the `document` input serve as valid. I rated it a Nit because it predates this phase.
- **runner.py:157-163, child processes survive (outside the diff):** on a timeout or cancellation only pandoc is killed; xelatex and mmdc children keep running. On cancellation pandoc isn't reaped either. D7's claim "kills pandoc" is literally true. I rated it a Nit because it predates this phase.
- **server.py:88, version from package metadata (R18, D15):** `version("pandoc-mcp")` reads the installed metadata. A version bump without reinstalling reports the old version, and a run from source without installing fails at startup with `PackageNotFoundError`. I rated it a Nit because the plan accepts this and notes.md says to rebuild.
- **scripts/gen_contract_docs.py:109, non-atomic rewrite (R17):** `DOCS.write_text` isn't atomic. A crash mid-write truncates the page, and the next `--check` fails loudly ("no generated markers"). Reruns are idempotent. I rated it a Nit because the failure is loud.
- **examples/contract_client.py:185, upload-link slots (R15):** each HTTP run holds one upload-link slot for the 600 s TTL, even after the link is used: uploads.py:53 counts used-up links until they expire. A run that fails between `create_upload_link` and the upload leaves the link open. I rated it a Nit because `upload_link_max_active` is 100 by default.
