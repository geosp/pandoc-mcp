"""
docs/tool-contracts.md's generated tables match the models and the code table (R17, D13)
"""

import subprocess
import sys
from pathlib import Path

from pydantic import Field
from scripts import gen_contract_docs as gen

from pandoc_mcp.replies import ConvertReply

SCRIPT = Path(gen.__file__)


def test_tables_are_up_to_date():
    run = subprocess.run([sys.executable, str(SCRIPT), "--check"], capture_output=True,
                         text=True)
    assert run.returncode == 0, run.stdout + run.stderr


def test_an_edited_model_makes_the_check_fail(monkeypatch):
    class Edited(ConvertReply):
        format: str = Field(description="An edited description")

    current = gen.DOCS.read_text()
    assert gen.render(current) == current
    monkeypatch.setitem(gen.REPLIES, "convert_document", Edited)
    assert gen.render(current) != current


def test_every_code_and_reply_field_is_documented():
    text = gen.DOCS.read_text()
    for code in gen.ERROR_CODES:
        assert f"| `{code}` |" in text
    for model in gen.REPLIES.values():
        for name in model.model_fields:
            assert f"| `{name}` |" in text, name
