import json
import runpy
import sys
from pathlib import Path

import pytest

from syren import __version__

MCP_CONFIG = Path(__file__).parents[2] / ".mcp.json"


def test_python_dash_m_runs_the_command(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["syren", "version"])
    with pytest.raises(SystemExit) as stopped:
        runpy.run_module("syren", run_name="__main__")
    assert stopped.value.code == 0
    assert capsys.readouterr().out.strip() == __version__


def test_the_checkout_starts_the_server_without_the_launcher_that_windows_locks() -> None:
    server = json.loads(MCP_CONFIG.read_text())["mcpServers"]["syren"]
    assert [server["command"], *server["args"]] == ["uv", "run", "-m", "syren", "mcp", "serve"]
