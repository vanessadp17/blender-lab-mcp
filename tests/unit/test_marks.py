from pathlib import Path
from typing import Any

import pytest

from syren import __version__
from tests.mcp_helpers import call, server_for
from tests.model_files import write_box_obj
from tests.unit.fake_blender import FakeBlender, ok

MARKED = f"\nmark_scene({__version__!r})\n"
TABLE = {"name": "table"}
CHANGING: list[tuple[str, dict[str, Any]]] = [
    ("execute_blender_code", {"code": "\nresult = {}", "changes_scene": True}),
    ("create_object", {**TABLE, "size_mm": [1, 1, 1]}),
    ("import_model", {**TABLE, "path": "box_mm.obj", "file_unit": "mm"}),
    ("move_object", {**TABLE, "location_mm": [1, 1, 1]}),
    ("rotate_object", {**TABLE, "rotation_deg": [1, 1, 1]}),
    ("delete_object", TABLE),
    ("clear_scene", {}),
    ("set_material", {**TABLE, "base_color": "#C0392B"}),
    ("add_light", {**TABLE, "kind": "point", "power_w": 10}),
    (
        "create_camera",
        {
            **TABLE,
            "look_at_mm": [0, 0, 1],
            "focal_length_mm": 5,
            "sensor_width_mm": 7,
            "resolution_px": [4, 3],
        },
    ),
]
READING: list[tuple[str, dict[str, Any]]] = [
    ("execute_blender_code", {"code": "\nresult = {}", "changes_scene": False}),
    ("blender_status", {}),
    ("list_objects", {}),
    ("get_object", TABLE),
    ("list_cameras", {}),
    ("render_camera", {}),
]


def sent(tmp_path: Path, tool: str, arguments: dict[str, Any]) -> str:
    write_box_obj(tmp_path / "assets" / "models", "mm")
    # the tool may reject this empty answer, only what it sent matters
    with FakeBlender(ok({})) as fake:
        call(server_for(fake.port, tmp_path), tool, **arguments)
    return fake.requests[0]["code"]


@pytest.mark.parametrize(("tool", "arguments"), CHANGING)
def test_a_tool_that_changes_the_scene_marks_it_last(
    tmp_path: Path, tool: str, arguments: dict[str, Any]
) -> None:
    code = sent(tmp_path, tool, arguments)
    assert code.endswith(MARKED)
    assert code.index("\nresult = ") < code.index("def mark_scene")


@pytest.mark.parametrize(("tool", "arguments"), READING)
def test_a_tool_that_only_reads_does_not_mark(
    tmp_path: Path, tool: str, arguments: dict[str, Any]
) -> None:
    assert "mark_scene" not in sent(tmp_path, tool, arguments)
