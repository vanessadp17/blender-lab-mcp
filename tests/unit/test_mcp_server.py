import asyncio
from pathlib import Path

import pytest
from mcp.server.fastmcp import FastMCP

from blender_lab import __version__
from blender_lab.bridge.client import BlenderClient
from blender_lab.config import Settings
from blender_lab.mcp_server import create_server
from tests.mcp_helpers import call
from tests.unit.fake_blender import FakeBlender, error, ok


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


@pytest.mark.parametrize(
    "tool", ["ping", "blender_status", "execute_blender_code", "create_object"]
)
def test_tools_are_described(tool: str, tmp_path: Path) -> None:
    async def run() -> str:
        tools = await server_for(1, tmp_path).list_tools()
        return next(t.description or "" for t in tools if t.name == tool)

    assert asyncio.run(run())


TABLE_MM: list[float] = [1200, 750, 740]


def created(size: list[float], name: str = "table") -> dict[str, object]:
    return {"name": name, "dimensions_mm": size, "location_mm": [0, 0, 0]}


def test_create_object_sends_millimetres_and_returns_the_readback(tmp_path: Path) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path), "create_object", name="table", size_mm=TABLE_MM
        )
    assert not failed
    assert data["dimensions_mm"] == TABLE_MM
    assert "def create_box" in fake.requests[0]["code"]
    assert "'size_mm': (1200.0, 750.0, 740.0)" in fake.requests[0]["code"]


def test_create_object_fails_when_blender_reports_the_wrong_scale(tmp_path: Path) -> None:
    with FakeBlender(ok(created([12000.0, 7500.0, 7400.0]))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "create_object", name="table", size_mm=TABLE_MM
        )
    assert failed


@pytest.mark.parametrize("size", [[0, 750, 740], [-1200, 750, 740], [1200, 750], [1e999, 1, 1]])
def test_create_object_rejects_bad_sizes_before_calling_blender(
    size: list[float], tmp_path: Path
) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_object", name="t", size_mm=size)
    assert failed
    assert fake.requests == []


def test_create_cylinder_sends_diameter_and_height_in_millimetres(tmp_path: Path) -> None:
    with FakeBlender(ok(created([80.0, 80.0, 300.0], "pipe"))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="pipe",
            shape="cylinder",
            diameter_mm=80,
            height_mm=300,
        )
    assert not failed
    assert data["dimensions_mm"] == [80.0, 80.0, 300.0]
    assert "def create_cylinder" in fake.requests[0]["code"]
    assert "'diameter_mm': 80.0" in fake.requests[0]["code"]


def test_create_cylinder_fails_when_blender_reports_the_wrong_scale(tmp_path: Path) -> None:
    with FakeBlender(ok(created([800.0, 800.0, 3000.0], "pipe"))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="pipe",
            shape="cylinder",
            diameter_mm=80,
            height_mm=300,
        )
    assert failed


@pytest.mark.parametrize(
    "args",
    [
        {"shape": "cylinder", "height_mm": 300},
        {"shape": "cylinder", "diameter_mm": 80},
        {"shape": "cylinder", "diameter_mm": 0, "height_mm": 300},
        {"shape": "cylinder", "diameter_mm": 80, "height_mm": 300, "size_mm": TABLE_MM},
        {"shape": "cylinder", "size_mm": TABLE_MM},
        {"shape": "box", "size_mm": TABLE_MM, "diameter_mm": 80},
        {"shape": "box"},
    ],
)
def test_create_object_rejects_arguments_that_do_not_match_the_shape(
    args: dict[str, object], tmp_path: Path
) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_object", name="t", **args)
    assert failed
    assert fake.requests == []


def test_create_object_sends_the_parent_name(tmp_path: Path) -> None:
    with FakeBlender(ok(created([50.0, 50.0, 700.0], "leg"))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="leg",
            size_mm=[50, 50, 700],
            parent_name="top",
        )
    assert not failed
    assert "'parent_name': 'top'" in fake.requests[0]["code"]


def test_create_object_does_not_send_a_parent_when_none_is_given(tmp_path: Path) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        call(server_for(fake.port, tmp_path), "create_object", name="t", size_mm=TABLE_MM)
    assert "'parent_name'" not in fake.requests[0]["code"]


def test_create_object_sends_the_label(tmp_path: Path) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="t",
            size_mm=TABLE_MM,
            label="table",
        )
    assert not failed
    assert "'label': 'table'" in fake.requests[0]["code"]


def test_create_object_rejects_an_empty_label_before_calling_blender(tmp_path: Path) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "create_object", name="t", size_mm=TABLE_MM, label=""
        )
    assert failed
    assert fake.requests == []


def test_instructions_mention_create_object(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "create_object" in server.instructions
