"""
The no-LLM example client drives every workflow on every transport, in both modes (R15)
"""

import subprocess
import sys
from pathlib import Path

import pytest
from examples.contract_client import run_scenario

from .conftest import requires_pandoc
from .protocol import DISCOVERY_MODES, TRANSPORTS, connect, protocol, stdio_env

pytestmark = [protocol, requires_pandoc]

EXAMPLE = Path(__file__).parent.parent / "examples" / "contract_client.py"
COMMON = ["text conversion", "binary conversion", "get_document", "list_assets", "error codes"]


@pytest.mark.parametrize("mode", DISCOVERY_MODES)
@pytest.mark.parametrize("transport", TRANSPORTS)
async def test_scenario(app_config, transport, mode):
    async with connect(app_config, transport, mode) as conn:
        passed = await run_scenario(conn.client, conn.http)
    assert set(COMMON) <= set(passed)
    if transport == "http":
        assert {"inline=false and download", "upload flow"} <= set(passed)
    else:
        assert {"inline=false", "upload links refused without HTTP"} <= set(passed)


@pytest.mark.parametrize("mode", DISCOVERY_MODES)
def test_cli_over_stdio_prints_no_urls(app_config, mode):
    command = f"{sys.executable} -m pandoc_mcp.server --mode stdio --tool-discovery {mode}"
    run = subprocess.run([sys.executable, str(EXAMPLE), "--stdio-command", command],
                         env=stdio_env(app_config), capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "ok: error codes" in run.stdout
    assert "http" not in run.stdout and "/documents/" not in run.stdout


async def test_a_tool_without_a_schema_is_a_contract_failure():
    """Against a server that advertises no outputSchema the client stops, not skips (R15)"""
    from types import SimpleNamespace

    from examples.contract_client import ContractError, Tools

    class OldServer:
        async def list_tools(self):
            return [SimpleNamespace(name="list_assets", output_schema=None)]

    with pytest.raises(ContractError, match="advertises no outputSchema"):
        await Tools(OldServer()).call("list_assets", {})
