## Review: 2026-12-15-kit-upgrade-typed-contracts (plan, phases 01 and 02, notes)

**Scope.** I checked the plan's claims against the repo at `cbe8023`. To check the kit claims I also read, without changing anything, the locked kit source at tag v0.4.0 (`~/.cache/uv/git-v0/checkouts/d5f2d8bdb7f01ea7/a90a076`) and the FastMCP 4.1.3 copy in `.venv`.

**Claims that hold up:**
- **Kit hooks:** `bootstrap_instructions()`, `run_http_transport()`, `tool_discovery` and `tool_search_max_results` all exist, as does the kit's `--tool-discovery` CLI flag.
- **Kit behavior:** `create_asgi_app()` calls `validate_configuration()` first. `output_validation_failed` lets error results through. `get_instructions` is registered only in dynamic mode.
- **Notes:** the line references (service.py:162, pandoc_service.py:197, runner.py:144) are accurate. The `meta.json` key inventory for D9 matches the code, including the initial commit. The ValueError raise-site inventory for D8 is complete.
- **FastMCP:** `run()` accepts `uvicorn_config`. A raised ToolError keeps its text when proxied through `call_tool`, so the phase 01 failure parity in R5 can hold.

### Major

**M1. The in-image suite can't see `examples/`, `scripts/` or `docs/`, so phase 02's in-image tests can't run.**
- **Where:** phase 02 tasks 6.1, 6.2 and 7.1; `Decisions › D12`, `D13`; R15, R17, R18.
- **Problem:** the Dockerfile copies only `pyproject.toml uv.lock README.md`, `src` and `assets` (Dockerfile COPY lines). The documented in-image command mounts only `tests` (README.md:219, docs/ARCHITECTURE.md). The notes' baseline mounts `tests` and `src`.
- **What breaks:**
  - 6.1 says "`tests/test_contract_client.py` runs it ... in-image", which needs `examples/`.
  - 6.2 says "a test runs `gen_contract_docs.py --check`", which needs `scripts/` and `docs/tool-contracts.md`.
  - 7.1 runs the in-image suite in both modes, so both tests above are part of it.
  - The R18 test reads `importlib.metadata.version`. In the image that is the version installed at build time, because `pyproject.toml` is not mounted. So it reads 0.2.0 only after a rebuild, and 7.1 doesn't say to rebuild first (only 7.2 does).
- **Fix:** none of the tasks updates the mounts or the README/ARCHITECTURE test command. A task should do that, and 7.1 should start with a rebuild.

**M2. R15 and task 6.1 require downloading by URL on transports that have no HTTP server.**
- **Where:** `Requirements › R15`; phase 02 task 6.1.
- **Problem:** R15 says "Given stdio or HTTP in either mode, ... it validates conversions (text, binary, `inline=false` plus download)". Task 6.1 says the client "also downloads the `inline=false` result by URL", and is tested over "memory, HTTP and stdio".
- **Evidence:** in stdio and memory runs nothing serves `/documents/...`. The tests' base URL is the fake `http://pandoc.test:8301` (tests/conftest.py:227), and stdio mode runs no HTTP routes.
- **Fix:** R15 already limits the upload flow to HTTP ("over HTTP, the upload flow"). The download needs the same limit, as phase 01 task 3.5 already does ("over HTTP only: ... a download by URL").

**M3. D8 changes the check_upload message on stdio, which R12 forbids, and the conflict isn't listed as an open question.**
- **Where:** `Requirements › R12`, `Decisions › D8`, notes.md#d8, `Open questions`.
- **Problem:** R12 says "the message equals today's text". notes.md#d8 says: "check_upload on stdio: today it says 'Unknown or expired upload_id'. The plan gives it `needs_http`, with the same message as create_upload_link. That is a text change ... recorded so /design-review can contest it."
- **Evidence:** today's message comes from check_upload/tool.py:199-201. Yet `Open questions` says "None".
- **Fix:** either make R12 allow this exception, or keep today's message under the `needs_http` code.

**M4. D7's `tool_errors` can't "return" a result as long as it is a context manager, and the plan doesn't say what replaces it.**
- **Where:** `Decisions › D7`; phase 02 tasks 2.2 and 3.2.
- **Problem:** D7 says "`results.tool_errors` *returns* the error `ToolResult`". Today it is a `@contextmanager` that raises ToolError (results.py:28-41), used as `with tool_errors(): ...` (convert_document/tool.py:93, get_document/tool.py:36). A context manager can't make the enclosing tool return a value.
- **What the plan leaves open:**
  - The new shape: a decorator (and whether FastMCP still sees the tool's signature through it), or try/except at each call site.
  - The existing unit test that relies on the raise: `test_conversion_error_hints` does `with pytest.raises(ToolError): with tool_errors(): raise ConversionError(...)` (tests/test_units.py:77-86). That test breaks, yet task 2.2's verify says "the existing tests pass unchanged" and no task updates it.
  - What a plain, uncoded `ValueError` becomes. Today it becomes a ToolError with its own text. Under "anything else becomes internal_error" its text is lost. Examples: `UnicodeEncodeError` from `contents.encode` at pandoc_service.py:253, or a pydantic `ValidationError` while building `DocumentMetadata`.

**M5. Logging internal errors with their traceback can break R14.**
- **Where:** `Requirements › R14`; phase 02 task 3.2; `Decisions › D7`.
- **Problem:** R14 says "No log line may hold ... a document id together with its filename". Task 3.2 logs `internal_error` "with its traceback".
- **Evidence:** a stored file's path is `<output_dir>/<id>/<filename>` (documents.py:62-63). An OSError on it, for example `stored.path.read_bytes()` at pandoc_service.py:239 racing the purge at :297-303, carries exactly that pair into the log.
- **Why it matters:** the notes treat the id plus the filename as enough to rebuild the download URL (notes.md#r14, on service.py:162). No planned test covers this path.
- **Fix:** log only the exception class or a redacted message, or narrow R14's wording.

### Nits

- **`Requirements › R6` / phase 01 task 3.3:** the R6 scenario requires the search result "with its `outputSchema`", but phase 01 delivers R6 and has no schemas yet (they arrive in phase 02, task 5.1). Phase 01 can't meet its own scenario.
- **Phase 01 `delivers: [R8]`:** R8 lists timeouts and TeX confinement. The existing suite tests neither, apart from string-only hint tests (tests/test_units.py:69-86). Those tests come only in phase 02 tasks 5.2 and 5.5, and phase 02's `delivers` doesn't list R8.
- **`Requirements › R4` / phase 01 task 2.2:** the bootstrap text must call download URLs shared secrets, but `INSTRUCTIONS` (server.py:20-52) never says so. Eager-mode clients, who get only `INSTRUCTIONS`, never see that rule. It should be added to `INSTRUCTIONS` too.
- **`Requirements › R9`:** R9 wants "a type and a description for every field". But pydantic writes `anyOf` for `str | None` and `$ref` for nested models, neither with a `type` key. Task 2.1's check covers descriptions only.
- **notes.md#d5 / `R10`:** a plain `model_dump(mode="json")` of `DocumentMetadata` adds all 14 optional keys as `null` to `get_document.metadata`, which today holds only the stored keys. Either decide on `exclude_unset` or state the change.
- **Phase 02 task 3.1:** it names `ToolProblem`, which neither the plan nor the notes define (D7 speaks only of "ValueError subclasses with a code").
- **notes.md#d4 / phase 01 task 1.1:** the tests will import `httpx2` directly, following the kit's tests, but it isn't declared in the dev group. `jsonschema` is added for exactly that reason, and today `httpx2` is only a transitive dependency of FastMCP.
- **Phase 01 task 4.1:** the verify step `docker compose config` fails unless `PANDOC_MCP_TOKEN` is set (docker-compose.yml:6, `${PANDOC_MCP_TOKEN:?...}`).
- **Phase 02 task 5.5:** it says "an `/etc/hostname` image is refused". Today the sandbox leaves the image out and adds a warning; the call doesn't fail (tests/test_server.py:154-163). The test should assert that behavior.

### Files cited
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/plan.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/phases/01-kit-upgrade.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/phases/02-typed-contracts.md
- /home/geo/develop/projects/pandoc-mcp/docs/plans/2026-12-15-kit-upgrade-typed-contracts/notes.md
- /home/geo/develop/projects/pandoc-mcp/Dockerfile
- /home/geo/develop/projects/pandoc-mcp/README.md
- /home/geo/develop/projects/pandoc-mcp/docs/ARCHITECTURE.md
- /home/geo/develop/projects/pandoc-mcp/docker-compose.yml
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/results.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/server.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/pandoc_service.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/documents.py
- /home/geo/develop/projects/pandoc-mcp/src/pandoc_mcp/features/check_upload/tool.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_units.py
- /home/geo/develop/projects/pandoc-mcp/tests/test_server.py
- /home/geo/develop/projects/pandoc-mcp/tests/conftest.py
