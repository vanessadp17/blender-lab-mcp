from pathlib import Path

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


def test_instructions_mention_list_objects(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "list_objects" in server.instructions
