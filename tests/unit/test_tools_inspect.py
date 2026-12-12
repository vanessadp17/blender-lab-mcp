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


@pytest.mark.parametrize("tool", ["list_objects", "get_object"])
def test_instructions_mention_the_read_tools(tool: str, tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert tool in server.instructions
