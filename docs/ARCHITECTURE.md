# Architecture

pandoc-mcp turns MCP tool calls into pandoc runs. It accepts a document (inline text, base64,
or the id of a stored document), runs pandoc in a throwaway directory, stores the result, and
returns it inline plus as a download link. This page explains how the pieces fit together. For
setup and usage, see the [README](../README.md); for the tools' typed replies and error codes,
see [tool-contracts.md](tool-contracts.md).

## The big picture

```mermaid
flowchart LR
    subgraph clients["MCP clients"]
        llm["Claude Code / other MCP clients"]
        browser["Browser / curl"]
    end

    subgraph container["pandoc-mcp container :8301"]
        server["pandoc-mcp<br/>Python, FastMCP"]
        pandoc["pandoc 3.x"]
        tex["xelatex"]
        mmdc["mermaid-cli<br/>+ Chromium"]
        store[("documents volume<br/>/data/documents")]
        assets[("assets/ (read-only)<br/>filters, defaults,<br/>reference docs, templates")]
    end

    llm -- "MCP over HTTP /mcp<br/>bearer token" --> server
    browser -- "POST /upload/{link token}<br/>GET /documents/{id}/{name}" --> server
    server -- "subprocess" --> pandoc
    pandoc -- "PDF output" --> tex
    pandoc -- "mermaid.lua filter" --> mmdc
    server --- store
    server --- assets
```

Everything runs in one container, and pandoc does the actual conversion work. The Python
server checks input, chooses pandoc's arguments, and stores and returns results. The same code
also runs over stdio on a developer machine, using whatever pandoc, xelatex and mmdc are
installed there.

## Code layers

The server is built on [mcp-service-kit](https://github.com/geosp/mcp-service-kit) v0.4.0,
which provides the stdio/HTTP transports, the CLI (`--mode`, `--port`, `--no-auth`,
`--tool-discovery`), env-based config, tool discovery and output validation. In `dynamic`
discovery (the default) the kit hides the tools behind `search_tools`, `call_tool` and
`get_instructions`, and sends the short `bootstrap_instructions()` at initialize instead of the
full instructions. In `eager` mode it lists every tool. Only the outer layer imports MCP.

```mermaid
flowchart TB
    subgraph mcp_layer["MCP layer"]
        server["server.py<br/>PandocMCPServer: instructions, bootstrap text, auth, main()"]
        service["service.py<br/>PandocMCPService: tool discovery, /upload/{token}, /documents"]
        tools["features/*/tool.py<br/>one tool per folder"]
        replies["replies.py<br/>reply models → outputSchema, structuredContent"]
        results["results.py<br/>error mapping (tool_errors/finish), inline content"]
    end

    subgraph logic["Business logic (no MCP imports)"]
        ps["pandoc_service.py<br/>PandocService.convert(): input → args → run → store"]
        runner["runner.py<br/>PandocRunner: subprocess, timeout, format tables"]
        docs["documents.py<br/>DocumentStore"]
        assets["assets.py<br/>AssetLibrary"]
        uploads["uploads.py<br/>UploadLinks"]
        lua["filters/*.lua<br/>mermaid, resources"]
        errors["errors.py<br/>ToolProblem: coded failures"]
    end

    server --> service --> tools --> ps
    tools --> replies & results
    ps --> runner & docs & assets & uploads
    runner -. "--lua-filter" .-> lua
    ps & runner & assets & uploads -. raise .-> errors
    results -. maps .-> errors
```

| Module | Responsibility |
|---|---|
| `config.py` | `AppConfig` = kit's `BaseServerConfig` (`MCP_*`) + `PandocConfig` (`PANDOC_MCP_*`) |
| `pandoc_service.py` | The single use case: resolve input, build the pandoc command, run, store |
| `runner.py` | Starts pandoc, applies the timeout, maps a failure to `ConversionError`; format → extension/MIME tables |
| `documents.py` | Id-based file store with metadata and retention purge |
| `assets.py` | Resolves admin-installed assets **by name** |
| `uploads.py` | Short-lived upload links: hashed tokens, file limits, `upload_id` grants |
| `replies.py` | One pydantic model per tool reply: the advertised `outputSchema` (open to added keys) and the builder of `structuredContent` |
| `errors.py` | `ToolProblem(ValueError)` subclasses, one per error code, and the code table the contract docs are generated from; no MCP imports |
| `results.py` | Error mapping (`tool_errors`/`finish`): a caught failure becomes an error result with `{"error": {code, message, details}}`, an unexpected one `internal_error`; and inline content for documents |

## A conversion, step by step

```mermaid
sequenceDiagram
    participant C as Client
    participant T as convert_document
    participant S as PandocService
    participant P as pandoc
    participant D as DocumentStore

    C->>T: contents | contents_base64 | document | input_path
    T->>S: convert(...)
    S->>S: exactly one input, size limit, guess input_format
    S->>S: check formats against pandoc's own lists
    S->>S: build args (defaults first, assets by name, mermaid filter if needed)
    S->>P: run in a temp dir (sandbox, TeX lockdown, timeout)
    P-->>S: output file + warnings (stderr)
    S->>D: save(bytes, name, metadata)
    D-->>S: id, URL
    S-->>T: ConversionResult
    T-->>C: summary + inline text or embedded base64 file + structured_content
```

Points worth knowing:

- **The input is one of four kinds.**
  - `contents`: text, typically something the LLM just wrote.
  - `contents_base64`: binary files such as docx, odt, epub or pptx.
  - `document`: chains on an earlier result or an upload.
  - `input_path`: a local file, only when local paths are allowed (stdio by default).
- **Every output is stored**, even when it is returned inline. The id makes multi-step
  round-trips (docx → md → edit → docx) possible without resending bytes.
- **Inline output.** Text comes back inline up to `MAX_INLINE_CHARS`, and binary up to
  `MAX_INLINE_BYTES` as an MCP `EmbeddedResource`. `inline=false` skips both.
- **Argument order matters.** `--defaults` goes first, so the flags that follow always override
  the defaults file. A defaults file cannot change the target format or the output path.
- **Formats come from pandoc.** They are read at startup (`--list-input/output-formats`), not
  from a hard-coded list.
- **Images come only from `resources`.** The listed documents are copied into
  `<workdir>/resources/`, and `filters/resources.lua` embeds matching images: a data URI for
  HTML, the media bag otherwise. Every other image path stays blocked by the sandbox.

## Uploads

```mermaid
sequenceDiagram
    participant L as LLM (MCP client)
    participant S as pandoc-mcp
    participant U as User browser / agent shell

    L->>S: create_upload_link(max_files) over /mcp (bearer token)
    S-->>L: /upload/<token> URL + upload_id
    L->>U: share the link (or run curl)
    U->>S: POST /upload/<token> (files)
    S-->>U: names, sizes, remaining (no ids)
    L->>S: check_upload(upload_id, wait_s)
    S-->>L: document ids → document / resources
```

The link is the only upload credential: `token_urlsafe(32)`, kept as a sha256 hash in memory.
It is upload-only, expires after `UPLOAD_LINK_TTL_S`, and closes after `max_files`. It is not
tied to an MCP session, because on protocol 2026-07-28 FastMCP's `session_id` changes with
every request. Instead the non-secret `upload_id`, which only the MCP caller receives, is the
handle for the results. The link will show up in transcripts; that is acceptable because it
is useless once spent or expired. A restart closes all links. Over stdio there are no links;
`input_path` is used instead.

## Storage

```
/data/documents/<uuid4 hex>/<filename>   the document
/data/documents/<uuid4 hex>/meta.json    source, formats, assets used, warnings, created
```

The random id is the access control for downloads: `GET /documents/<id>/<filename>` needs no
token, so treat links like shared secrets. Uploads need a link (see above). Documents older
than `RETENTION_DAYS` are purged at most once an hour, during a conversion.

## Assets

`assets/{filters,defaults,reference-docs,templates}` is installed by the administrator. In
Docker it is a read-only mount. Clients pass bare names (`"academic-pdf"`). Anything that looks
like a path is rejected, and a JSON filter is only offered if it is already executable. Adding a
style or filter therefore means dropping a file in that directory, with no code change.

## Mermaid

`filters/mermaid.lua` ships with the package and is not an asset. The server adds it
automatically when the input contains a mermaid code block and `mmdc` was found at startup.
It renders according to pandoc's output format:

- HTML: inline SVG, with a unique id per diagram.
- LaTeX/PDF: vector PDF.
- Office and other formats: PNG via the media bag.
- Markdown outputs: the code block is left as is.

A diagram that fails to render stays as code, and mermaid's error becomes a warning. This lets
the LLM fix the diagram and retry. Over HTTP the filter runs under `--sandbox`, which is fine
because it calls `pandoc.pipe` and writes its own temp files.

## Security model

The threat is an untrusted document or client over HTTP. Each defence maps to a concrete
attack that was tested:

| Attack | Defence |
|---|---|
| Image or include reference pulls in a server file (`![x](/etc/passwd)` → docx) | `--sandbox` (on unless local paths are allowed) |
| Raw LaTeX `\input{/etc/passwd}`, `\write18` | TeX env `openin_any=p openout_any=p shell_escape=f` |
| Client-chosen filter, defaults file or template path runs code | Assets by name only; no chmod |
| Path traversal in upload names or output files | `safe_filename`, no `output_path` over HTTP |
| Runaway conversion | Subprocess timeout, then kill; input size limit |
| Unauthenticated use | Bearer token on `/mcp` (`BearerTokenVerifier`) |
| Server token handed to users or shells to upload | Upload links: upload-only, minutes, N files, hashed |
| Image reference used to read arbitrary files | Only listed `resources` are readable, by file name |

These are accepted risks. Filters in `assets/` are trusted code. Chromium runs mermaid without
its own sandbox, but inside the container, with mermaid's `strict` security level.
`PANDOC_MCP_MERMAID=false` turns it off.

## Extending

- **New tool:** add `features/<name>/tool.py` with `register_tool(mcp, pandoc: PandocService)`.
  It is discovered automatically. Keep the logic in `PandocService`. Give the reply a model in
  `replies.py`, declare `@mcp.tool(output_schema=output_schema(Model))`, build
  `structuredContent` with `Model(...).structured()`, and run the whole body in
  `with tool_errors("<name>") as call:` … `call.result = ToolResult(...)`, then
  `return finish(call, "<name>")`. Raise a coded `ToolProblem` from `errors.py` for anything
  the caller can fix; add a new code to `ERROR_CODES` (codes are only ever added), then run
  `uv run scripts/gen_contract_docs.py`.
- **New option for `convert_document`:** add the parameter in the tool and the matching pandoc
  flag in `PandocService.convert`. If the option can name a file, make it an asset kind, never a
  path.
- **New format quirk:** update the tables in `runner.py` (`EXTENSIONS`, `BINARY_FORMATS`,
  `INPUT_BY_EXTENSION`, `MIME_TYPES`).

## Testing

Tests go through a real `fastmcp.Client` against the in-process server. HTTP routes are tested
via an ASGI transport (`httpx`, and `httpx2` for Streamable HTTP in the protocol tests). Tests
that need `pandoc`, `xelatex` or `mmdc` are skipped when those are missing.

- The `--tool-discovery` pytest option (default `dynamic`) sets the discovery mode of every
  ordinary test server, so the suite runs once per mode. Tests call tools through
  `tests/protocol.py`'s `open_client()` (or `call()` for the raw result): through `call_tool` in
  dynamic mode, directly in eager mode.
- `tests/test_protocol.py` pins its own mode and runs only in the `dynamic` pass. It covers both
  modes over memory, Streamable HTTP (in-process, with the bearer token) and a stdio subprocess:
  the listed tools, proxied-equals-direct results, exact-name search, authentication, the
  upload flow and downloads.
  It also checks that each tool's schema is the same in both modes, that every success validates
  against it, and that each error code comes back with its envelope, direct and proxied.
- `tests/test_contract_client.py` runs the no-LLM example client on every transport and mode;
  `tests/test_contract_docs.py` fails when docs/tool-contracts.md's generated tables are stale.

The full suite runs inside the image, in both modes, under a `pandoc-mcp:test` tag that never
replaces the deployed `pandoc-mcp:latest`:

```bash
docker build -t pandoc-mcp:test . && docker run --rm --user 0 \
  -v $PWD/src:/app/src:ro -v $PWD/tests:/app/tests:ro -v $PWD/examples:/app/examples:ro \
  -v $PWD/scripts:/app/scripts:ro -v $PWD/docs:/app/docs:ro pandoc-mcp:test \
  sh -c 'uv sync --frozen -q && uv run --frozen pytest -q -p no:cacheprovider --tool-discovery dynamic \
         && uv run --frozen pytest -q -p no:cacheprovider --tool-discovery eager'
```
