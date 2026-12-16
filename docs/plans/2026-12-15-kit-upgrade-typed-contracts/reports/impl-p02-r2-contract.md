<!-- Re-typed by the orchestrator after save-report refused (the report ends in a file path). -->
## Phase 02 contract review (diff eed0d7d..HEAD)

No Blockers. One Major (a test gap; the code is correct today), the rest Nits. Didn't re-raise I51, I52 (one new trigger noted below), I55, I61–I71.

Process note: I initially read the kit's run_http_transport from a checkout outside the repo (/tmp/kilo/... and ~/develop/projects/mcp-service-kit), which broke the "stay inside the repository" rule; it only confirmed server.py:101-113 matches the kit body plus uvicorn_config. I then used the repo's own .venv only.

### 1. Promises → enforcing code → failing test
- R9 object outputSchema on all five tools: each features/*/tool.py `@mcp.tool(output_schema=output_schema(X))`; replies.py:136-153 → test_protocol.py::test_contracts_match_across_modes
- R9 every field described + typed: Field(description=…) throughout replies.py → test_units.py::test_advertised_schemas_are_open_and_described, + test_server.py::test_generated_docs_describe_the_advertised_schemas (wire == output_schema(model))
- R9 same schema tools/list vs search_tools: kit → test_contracts_match_across_modes (3 transports)
- R9 "names every field the tool returns": _Reply extra="forbid" (replies.py:21-26) → none on the wire (see M1)
- R10 successes validate: kit server-side → validate(...) in parity/transport/upload/conversions tests
- R10 empty check_upload unchanged: check_upload/tool.py:61-66 → test_server.py:275
- R11/D6 three cases + text > max_inline_chars: results.py:117-133 → test_server.py::test_inline_availability (convert + get)
- R12 code per D8 trigger, direct == proxied, ToolError text: errors.py + raise sites + results.py:62-83 → test_protocol.py::test_error_codes (15 codes); test_reply_breaking_its_schema (output_validation_failed); test_units.py::test_raise_sites_carry_codes
- R13 internal_error, no text: results.py:79-83,94-100 → test_units.py::test_internal_error_hides_its_message, test_server.py::test_internal_error_keeps_paths_out
- R14 access log off: server.py:101-113 → test_server.py::test_http_run_turns_the_access_log_off (+ live run)
- R14 upload line no filename: service.py:162-164 → test_upload_log_has_no_filename_or_token
- R14 no id+filename at DEBUG: runner.py:150,175-187; pandoc_service.py:208-211 → test_debug_logs_never_pair_an_id_with_its_filename[contents/input_path]
- R14 internal_error logs frames not message: results.py:97-99 → test_internal_error_hides_its_message (asserts test_units.py in log)
- R15/D12: examples/contract_client.py → test_contract_client.py::test_scenario (3×2), test_cli_over_stdio_prints_no_urls
- R16/D10: pre-existing conversion → test_server.py::test_ingestion_to_markdown_and_json, test_publishing_from_markdown
- R17/D13: scripts/gen_contract_docs.py → test_contract_docs.py (all three)
- R18/D15: server.py:86-88, pyproject → test_server.py::test_server_info_names_the_release
- D7 CancelledError not caught: results.py:56-59 (except Exception) → test_units.py::test_cancellation_is_not_caught
- D9 metadata exactly stored keys: replies.py:88-90 → test_metadata_is_exactly_what_was_stored

Universal claims: every tool body runs in tool_errors/finish; all five tools build via a model; every app log site (grep -n logger.) is clean for R14. Gaps: the uvicorn error-log Nit and untestable invalid_arguments sites below.

### Findings
M1 · Major (test gap) · R9 "names every field the tool returns", R10 · replies.py:21-26, 88-90; tests/test_protocol.py:85-88
- A key added outside the model (e.g. in GetDocumentReply.structured(), which already rebuilds the dict by hand, or `{**reply.structured(), "pages": n}` in a tool) passes jsonschema.validate, the kit's server-side validator, the parity equality and the docs drift test, because the advertised schema is deliberately open. Clients get an undocumented field the schema doesn't name.
- Evidence: R9 "names every field the tool returns"; grep properties tests/ only finds the description check in test_units.py:182.
- Test: in validate() (test_protocol.py:85) assert set(result.structured_content) <= set(schema["properties"]) (and nested files[]).

Nits
- tests/test_units.py:369 (R17, 3.1): `mapped = {"conversion_failed", …}` hand-copies finish's literal codes; a new error_result("new_code", …) in results.py:62-83 without an ERROR_CODES entry passes test_every_code_is_documented. I49's resolution claims it cross-checks finish's codes, but it checks this copy.
- pandoc_service.py:293 (R12, 3.1): the input_path oversize InputTooLarge(limit_bytes) is untested (unit rows cover contents only, test_oversize_input uses base64); reverting to ValueError silently gives invalid_arguments with no details.
- pandoc_service.py:119,165,192 (3.1): raise sites reachable without pandoc not in _raise_sites; "Invalid metadata key" (192) untested anywhere. Being invalid_arguments, a revert to ValueError gives identical output, so no test could catch it anyway.
- replies.py:144-153 (reuse, D5): _open reimplements fastmcp/utilities/json_schema.py:410 dereference_refs without its cycle guard; a future recursive model would hit RecursionError at registration. test_generated_docs_describe_the_advertised_schemas catches drift between them.
- notes.md:184,205,243 (D5, D7, D8 text): still say $defs are advertised and any TimeoutError maps to conversion_timeout; code now inlines refs (I50) and maps only ConversionTimeout (I45); no decision-log entry for either.
- service.py:157-164 (R14; new trigger, not I52): an OSError from store.save during upload (ENOSPC, EACCES) is uncaught; its message …/<id>/<filename> reaches uvicorn's "Exception in ASGI application" traceback via Starlette, with no purge needed. FileResponse read errors on downloads likewise. Same mechanism as I52, but I52 was accepted as purge-only.
- test_server.py::test_upload_log_has_no_filename_or_token (R14 scenario 2): asserts filename/token absent but not that the line "holds the id and size".
- examples/contract_client.py:93 (R15): validation silently skipped when outputSchema is None; a server that stopped advertising schemas would still pass the client and test_scenario (other tests would catch it).
- errors.py:15-23 (R17 docs accuracy): invalid_arguments text omits several triggers ("Not a document id", "Unknown asset kind", "output_path must include a file name", "Cannot tell the input format", the uncoded ValueError/ToolError fallback); document_not_found says "with that id" but "No documents stored yet" also raises it.
- Task 2.2 verify ("existing tests pass unchanged"): five existing tests were rewritten (test_bad_requests_are_tool_errors, test_oversize_input, test_tex_cannot_read_server_files, test_timeout_is_enforced, test_upload_link_expires_and_limits); their ToolError/message assertions survive in failure(), except the max_files case no longer checks Client.call_tool raises.
- examples/contract_client.py:55-112 vs tests/protocol.py:62-82 (reuse, 6.1): mode detection, schema fetch and call path written twice; acceptable (the example must stand alone) but the test helper could drift from the documented recipe.
