from pathlib import Path

import pytest

from tests.mcp_helpers import call, server_for
from tests.unit.fake_blender import FakeBlender, ok

OBJECTS: list[dict[str, object]] = [
    {"name": "leg", "type": "MESH", "parent_name": "top", "label": "leg"},
    {"name": "top", "type": "MESH", "parent_name": None, "label": "table"},
]


def test_list_objects_returns_what_blender_reports(tmp_path: Path) -> None:
    with FakeBlender(ok({"objects": OBJECTS})) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "list_objects")
    assert not failed
    assert data == {"objects": OBJECTS}
    assert "def list_objects" in fake.requests[0]["code"]
    assert "result = list_objects(**{})" in fake.requests[0]["code"]


def test_get_object_sends_the_name_and_returns_millimetres(tmp_path: Path) -> None:
    table = {
        "name": "table",
        "type": "MESH",
        "parent_name": None,
        "label": "table",
        "dimensions_mm": [1500.0, 800.0, 750.0],
        "location_mm": [0.0, 0.0, 0.0],
        "rotation_deg": [0.0, 0.0, 90.0],
    }
    with FakeBlender(ok(table)) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "get_object", name="table")
    assert not failed
    assert data == table
    assert "def get_object" in fake.requests[0]["code"]
    assert "result = get_object(**{'name': 'table'})" in fake.requests[0]["code"]


def test_get_object_rejects_an_empty_name_before_calling_blender(tmp_path: Path) -> None:
    with FakeBlender(ok({})) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "get_object", name="")
    assert failed
    assert fake.requests == []


def test_list_cameras_returns_what_blender_reports(tmp_path: Path) -> None:
    camera = {
        "name": "phone",
        "location_mm": [2400.0, -2600.0, 1600.0],
        "rotation_deg": [70.5, 0.0, 45.0],
        "focal_length_mm": 5.96,
        "sensor_width_mm": 7.935,
        "sensor_height_mm": 5.95,
        "resolution_px": [5712, 4284],
        "fov_deg": [67.3, 53.1],
        "profile": "iphone_17",
        "lens": "main",
        "f_number": 1.6,
        "focus_distance_mm": 3600.0,
        "target": {"name": None, "point_mm": [0.0, -200.0, 400.0], "frame_offset_pct": [0.0, 0.0]},
        "is_scene_camera": True,
    }
    with FakeBlender(ok({"cameras": [camera]})) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "list_cameras")
    assert not failed
    assert data == {"cameras": [camera]}
    assert "def list_cameras" in fake.requests[0]["code"]
    assert "result = list_cameras(**{})" in fake.requests[0]["code"]


@pytest.mark.parametrize("tool", ["list_objects", "get_object", "list_cameras"])
def test_instructions_mention_the_read_tools(tool: str, tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert tool in server.instructions
