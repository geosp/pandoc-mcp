import shutil
from pathlib import Path

import pytest

from pandoc_mcp.config import AppConfig, PandocConfig

from .protocol import BASE_URL, make_server

ASSETS_DIR = Path(__file__).parent.parent / "assets"

requires_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not on PATH")
requires_xelatex = pytest.mark.skipif(shutil.which("xelatex") is None, reason="xelatex not on PATH")
requires_mermaid = pytest.mark.skipif(shutil.which("mmdc") is None, reason="mmdc not on PATH")

DISCOVERY_MODES = ("dynamic", "eager")
PANDOC_TOOLS = {"convert_document", "get_document", "list_assets", "create_upload_link",
                "check_upload"}
DISCOVERY_TOOLS = {"search_tools", "call_tool", "get_instructions"}


def pytest_addoption(parser):
    parser.addoption(
        "--tool-discovery", choices=DISCOVERY_MODES, default="dynamic",
        help="Tool discovery mode of the test servers; run the suite once per mode")


def pytest_collection_modifyitems(config, items):
    """Protocol tests pin their own mode, so they run once: in the default dynamic pass"""
    if config.getoption("--tool-discovery") == "dynamic":
        return
    skip = pytest.mark.skip(reason="protocol tests pin their mode; they run in the dynamic pass")
    for item in items:
        if item.get_closest_marker("protocol"):
            item.add_marker(skip)


@pytest.fixture
def tool_discovery(request) -> str:
    return request.config.getoption("--tool-discovery")


@pytest.fixture
def app_config(tmp_path, monkeypatch, tool_discovery) -> AppConfig:
    for name in ("MCP_TRANSPORT", "MCP_AUTH_ENABLED", "MCP_TOOL_DISCOVERY",
                 "MCP_TOOL_SEARCH_MAX_RESULTS", "PANDOC_MCP_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    config = AppConfig(pandoc=PandocConfig(
        public_base_url=BASE_URL,
        output_dir=tmp_path / "documents",
        assets_dir=ASSETS_DIR,
        timeout_s=60,
    ))
    config.server.transport = "stdio"
    config.server.tool_discovery = tool_discovery
    return config


@pytest.fixture
def server(app_config):
    """An initialized stdio-config server in the suite's discovery mode"""
    server = make_server(app_config)
    server.service.initialize()
    return server
