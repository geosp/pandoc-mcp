Phase 02 scope review (diff `eed0d7d`..HEAD). I found two Majors and three Nits. The two Majors are cases where two mechanisms are each correct alone but disagree once combined.

## Major 1: get_document and convert_document use different text/binary rules, so EPUB comes back as corrupted "text" (R11, D6; docs promise)

- **Where:**
  - `src/pandoc_mcp/features/get_document/tool.py:38` decides text vs binary with `stored.extension in TEXT_EXTENSIONS`.
  - `convert_document` decides it with `is_binary(output_format)` (`pandoc_service.py:64-66`).
  - Both feed `results.document_result` (`results.py:123,126`), which now writes that decision into the typed `inline_content` field.
- **Evidence:**
  - `runner.py:84` builds `TEXT_EXTENSIONS` from `EXTENSIONS.values()`. That set includes `"epub"`, because `epub2` and `epub3` map to `"epub"`.
  - I checked this read-only: `sorted(TEXT_EXTENSIONS)` contains `'epub'`, and `is_binary("epub")` is True.
  - `docs/tool-contracts.md:141` promises that binary output "(DOCX, PDF, ODT, EPUB, PPTX)" comes back as `resource`.
- **Failure scenario:**
  1. A client converts markdown to `epub`, or uploads an `.epub` (the ingestion role, R16). `convert_document` returns `inline_content: "resource"`, which is correct.
  2. The client then calls `get_document {"document": <that id>}`.
  3. The bytes are decoded with `utf-8, "replace"`. A small EPUB comes back as `inline_content: "text"`, with corrupted text in `content[1]`.
  4. An EPUB above 50,000 characters but under 5 MB gets `none`/`too_large`, although the binary limit would have inlined it.
  5. A no-LLM client that follows the contract (`text` means use `content[1].text`) silently gets a broken file.
- **Reverse mismatch:** formats that convert treats as text but get treats as binary, such as `rtf`, `ipynb`, `icml`, `ms`, `opml`, `fb2`, `jira` and `muse`, report `text` from convert and `resource` from get for the same document. Those results are correct, but they differ between the two tools.
- **Why it still counts:** the split predates this phase (notes.md#audit names both sources). This phase turns it into a contract field and documents it wrongly.
- **Test that exposes it:** extend `tests/test_server.py::test_inline_availability` with `("epub", {}, True, ("resource", None))`. It already checks `fetched`; with `epub` the `get_document` result fails.

## Major 2: FastMCP logs tool arguments, URLs included, when the server runs at DEBUG (R14, D11, README:217-220)

- **Where:** `server.py:106-118`. `run_http_transport` passes `log_level=<root level>` to `FastMCP.run`.
- **Evidence:**
  - FastMCP 4.2.10 `fastmcp/server/mixins/transport.py` wraps serving in `with temporary_log_level(log_level)`, which sets FastMCP's own logger to that level.
  - `fastmcp/server/mixins/mcp_operations.py:285-286` then logs `"Handler called: call_tool %s with %s", key, arguments` at DEBUG.
- **Failure scenario:**
  1. An operator runs `pandoc-mcp --mode http --log-level DEBUG`.
  2. A client calls `get_document {"document": "https://host/documents/<id>/report.docx"}`, or passes URLs in `resources`. The tool descriptions invite this: "Id (or URL)" at `convert_document/tool.py:37`, "Document id or URL" at `get_document/tool.py:22`.
  3. In dynamic mode the same happens inside the `call_tool` arguments.
  4. `docker logs` then holds the full download URL, which R14 forbids ("No log line the server writes when run as pandoc-mcp may hold … a document id together with its filename").
- **New evidence beyond I51:** the round-1 fix for I47 made the phase promise this at DEBUG too. `tests/test_server.py:516` says "Even at DEBUG, no server log line names a stored document's filename". But that test:
  - uses the in-memory transport, which never enters `temporary_log_level`;
  - passes `contents`, not a URL;
  - cannot see `fastmcp.*` records anyway.

  The live `docker logs` check ran at INFO and passed no URL argument. So the property is tested only at a smaller scope than promised.
- **Test that exposes it:** start the container with `--log-level DEBUG`, call `get_document` with the URL form of a stored id, and grep `docker logs` for `/documents/`. In-process, attach a handler to `logging.getLogger("fastmcp")`, run `run_http_async(log_level="debug")` or call `temporary_log_level("debug")`, then make the URL call.
- **Possible fixes:** document that DEBUG logs tool arguments, or pin the `fastmcp.server.mixins.mcp_operations` logger at INFO or above. D11 rejected a redacting filter, so the choice is yours.

## Nits

- **`examples/contract_client.py:93`:** `Tools.call` skips jsonschema validation when `schema is None`. A tool that stopped advertising an `outputSchema` (an R9 regression) would pass the R15 client silently. Nit, because the suite's `test_contracts_match_across_modes` catches it.
- **`docs/tool-contracts.md` (hand-written, outside the generated markers):** the limits 50,000 characters, 5 MB, 120 s and 7 days are hand-written copies of config defaults, and `--check` doesn't cover them. Nit, because R17 only promises that the reply and error tables are generated.
- **`src/pandoc_mcp/replies.py:824-834`:** `_open` inlines `$ref`s recursively with no cycle guard, so a future self-referencing reply model would recurse forever. Nit, because no current model is recursive.

## Checked and consistent

- **Error mapping:** `tool_errors` and `finish` build a fresh `ToolCall` per invocation, wrap all five bodies (reply building included), and let `CancelledError` through.
- **Limits:** each is checked at its documented scope.
  - `MAX_RESOURCES`: per conversion.
  - `max_input_bytes`: per input, and cumulatively across input plus resources.
  - `upload_link_max_files`: per link.
  - `max_links`: across the server's open links.
  - `timeout_s`: per pandoc run, now `ConversionTimeout` only.
- **Inline limits:** applied per document.
- **Output validation:** the kit's validator checks against the same open schema advertised in both modes, and skips error results.
- **Schemas across modes:** compared per transport.
- **Error codes:** each one triggered in both modes, plus a direct-vs-proxied comparison in dynamic mode.
- **Logs:** the upload log line and the DEBUG runner line hold no filename, and `uvicorn_config={"access_log": False}` reaches `uvicorn.Config`.
- **R16 and R11:** the role tests and inline tests run in both suite passes.
