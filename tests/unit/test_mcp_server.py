import asyncio
from pathlib import Path
from typing import Any

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session

from blender_lab import __version__
from blender_lab.bridge.client import BlenderClient
from blender_lab.config import Settings
from blender_lab.mcp_server import create_server
from tests.unit.fake_blender import FakeBlender, error, ok


def call(server: FastMCP, tool: str, **arguments: Any) -> tuple[bool, dict[str, Any]]:
    async def run() -> tuple[bool, dict[str, Any]]:
        async with create_connected_server_and_client_session(server._mcp_server) as session:
            outcome = await session.call_tool(tool, arguments)
            return outcome.isError, outcome.structuredContent or {}

    return asyncio.run(run())


def server_for(port: int, tmp_path: Path) -> FastMCP:
    settings = Settings(root=tmp_path)
    return create_server(settings, BlenderClient("127.0.0.1", port, 1.0))


def test_ping_reports_version_and_paths(tmp_path: Path) -> None:
    failed, data = call(server_for(1, tmp_path), "ping")
    assert not failed
    assert data["version"] == __version__
    assert data["assets_dir"] == str(tmp_path / "assets")
    assert data["out_dir"] == str(tmp_path / "out")


def test_blender_status_connected(tmp_path: Path) -> None:
    probe = {"blender_version": "5.3.0", "unit_system": "METRIC"}
    with FakeBlender(ok(probe)) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "blender_status")
    assert not failed
    assert data["connected"] is True
    assert data["blender_version"] == "5.3.0"
    assert "def probe" in fake.requests[0]["code"]


def test_blender_status_unreachable_explains_how_to_fix(tmp_path: Path) -> None:
    failed, data = call(server_for(1, tmp_path), "blender_status")
    assert not failed
    assert data["connected"] is False
    assert "add-on" in data["hint"]


def test_execute_blender_code_returns_result_and_output(tmp_path: Path) -> None:
    with FakeBlender(ok({"n": 3}, stdout="printed")) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "execute_blender_code", code="x")
    assert not failed
    assert data["result"] == {"n": 3}
    assert data["stdout"] == "printed"
    assert fake.requests[0]["strict_json"] is False


def test_execute_blender_code_surfaces_blender_errors(tmp_path: Path) -> None:
    with FakeBlender(error("Traceback: boom")) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "execute_blender_code", code="x")
    assert failed


def test_instructions_point_at_real_tools(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "blender_status" in server.instructions


@pytest.mark.parametrize("tool", ["ping", "blender_status", "execute_blender_code"])
def test_tools_are_described(tool: str, tmp_path: Path) -> None:
    async def run() -> str:
        tools = await server_for(1, tmp_path).list_tools()
        return next(t.description or "" for t in tools if t.name == tool)

    assert asyncio.run(run())
