from collections.abc import Iterator
from pathlib import Path

import pytest
from mcp.server.fastmcp import FastMCP

from blender_lab.bridge.client import BlenderClient
from blender_lab.config import Settings
from blender_lab.mcp_server import create_server
from tests.mcp_helpers import call

FRESH_SCENE = "import bpy\nbpy.ops.wm.read_homefile(use_factory_startup=True)\nresult = {}"


@pytest.fixture
def server(blender_client: BlenderClient, tmp_path: Path) -> Iterator[FastMCP]:
    blender_client.execute(FRESH_SCENE)
    yield create_server(Settings(root=tmp_path), blender_client)
    blender_client.execute(FRESH_SCENE)


def test_new_project_is_empty_and_blender_still_answers(server: FastMCP, tmp_path: Path) -> None:
    failed, _ = call(server, "new_project", name="shop")
    assert failed
    failed, data = call(server, "new_project", name="shop", open_scene="discard")
    assert not failed
    path = tmp_path / "projects" / "shop" / "shop.blend"
    assert data == {"name": "shop", "path": str(path)}
    assert path.is_file()
    assert call(server, "list_objects")[1] == {"objects": []}
    failed, box = call(server, "create_object", name="table", size_mm=[1200, 750, 740])
    assert not failed
    assert box["dimensions_mm"] == pytest.approx([1200, 750, 740])
