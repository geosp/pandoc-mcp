"""
Generate the reply-field and error-code tables in docs/tool-contracts.md

The tables come from the reply models (src/pandoc_mcp/replies.py) and the code table
(src/pandoc_mcp/errors.py), between `<!-- generated:NAME -->` and `<!-- /generated:NAME -->`
markers. The rest of the page is written by hand.

    uv run scripts/gen_contract_docs.py           # rewrite the tables
    uv run scripts/gen_contract_docs.py --check   # exit 1 if they are out of date
"""

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from pandoc_mcp.errors import ERROR_CODES
from pandoc_mcp.replies import (
    ConvertReply,
    GetDocumentReply,
    ListAssetsReply,
    UploadLinkReply,
    UploadStatusReply,
    output_schema,
)

DOCS = Path(__file__).resolve().parent.parent / "docs" / "tool-contracts.md"
REPLIES = {
    "convert_document": ConvertReply,
    "get_document": GetDocumentReply,
    "list_assets": ListAssetsReply,
    "create_upload_link": UploadLinkReply,
    "check_upload": UploadStatusReply,
}


def type_of(node: dict[str, Any], defs: dict[str, Any]) -> str:
    """A JSON Schema node as a short type: string, integer | null, array of AssetInfo, ..."""
    if "$ref" in node:
        return node["$ref"].rsplit("/", 1)[1]
    if "anyOf" in node:
        return " or ".join(type_of(option, defs) for option in node["anyOf"])
    if "enum" in node:  # in a table cell, so no "|"
        return ", ".join(f"`{value}`" for value in node["enum"])
    if node.get("type") == "array":
        return f"array of {type_of(node.get('items', {}), defs)}"
    return node.get("type", "any")


def field_rows(schema: dict[str, Any], defs: dict[str, Any], prefix: str = "") -> list[str]:
    required = set(schema.get("required", []))
    rows = []
    for name, prop in schema.get("properties", {}).items():
        key = f"{prefix}{name}"
        rows.append(f"| `{key}` | {type_of(prop, defs)} | {'yes' if name in required else 'no'} "
                    f"| {prop.get('description', '')} |")
        nested = prop.get("items", prop)
        ref = nested.get("$ref")
        if ref:
            target = defs[ref.rsplit("/", 1)[1]]
            suffix = "[]." if prop.get("type") == "array" else "."
            rows += field_rows(target, defs, f"{key}{suffix}")
    return rows


def replies_table() -> str:
    parts = []
    for tool, model in REPLIES.items():
        schema = output_schema(model)
        defs = schema.get("$defs", {})
        parts += [f"### `{tool}`", "", schema.get("description", ""), "",
                  "| Field | Type | Always present | Meaning |", "| --- | --- | --- | --- |",
                  *field_rows(schema, defs), ""]
    return "\n".join(parts).rstrip("\n")


def errors_table() -> str:
    rows = ["| Code | Meaning |", "| --- | --- |"]
    rows += [f"| `{code}` | {meaning} |" for code, meaning in ERROR_CODES.items()]
    return "\n".join(rows)


SECTIONS = {"replies": replies_table, "errors": errors_table}


def render(text: str) -> str:
    for name, build in SECTIONS.items():
        pattern = re.compile(rf"(<!-- generated:{name} -->\n)(?:.*?\n)?(<!-- /generated:{name} -->)",
                             re.DOTALL)
        if not pattern.search(text):
            raise SystemExit(f"{DOCS} has no generated:{name} markers")
        text = pattern.sub(lambda m: m.group(1) + build() + "\n" + m.group(2), text)
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--check", action="store_true", help="fail if the tables are stale")
    args = parser.parse_args()
    current = DOCS.read_text()
    fresh = render(current)
    if args.check:
        if fresh != current:
            print(f"{DOCS} is out of date: run uv run scripts/gen_contract_docs.py")
            sys.exit(1)
        print(f"{DOCS} is up to date")
        return
    DOCS.write_text(fresh)
    print(f"wrote {DOCS}")


if __name__ == "__main__":
    main()
