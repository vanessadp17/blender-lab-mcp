from pathlib import Path

import pytest

from tests.mcp_helpers import call, server_for
from tests.unit.fake_blender import FakeBlender, ok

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


def test_create_sphere_sends_its_diameter_in_millimetres(tmp_path: Path) -> None:
    with FakeBlender(ok(created([220.0, 220.0, 220.0], "ball"))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="ball",
            shape="sphere",
            diameter_mm=220,
        )
    assert not failed
    assert data["dimensions_mm"] == [220.0, 220.0, 220.0]
    assert "def create_sphere" in fake.requests[0]["code"]
    assert "'diameter_mm': 220.0" in fake.requests[0]["code"]


def test_create_plane_sends_two_sizes_and_expects_no_height(tmp_path: Path) -> None:
    with FakeBlender(ok(created([4000.0, 3000.0, 0.0], "floor"))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="floor",
            shape="plane",
            size_mm=[4000, 3000],
        )
    assert not failed
    assert data["dimensions_mm"] == [4000.0, 3000.0, 0.0]
    assert "def create_plane" in fake.requests[0]["code"]
    assert "'size_mm': (4000.0, 3000.0)" in fake.requests[0]["code"]


@pytest.mark.parametrize(
    ("args", "reported"),
    [
        ({"shape": "sphere", "diameter_mm": 220}, [2200.0, 2200.0, 2200.0]),
        ({"shape": "sphere", "diameter_mm": 220}, [220.0, 220.0, 110.0]),
        ({"shape": "plane", "size_mm": [4000, 3000]}, [4.0, 3.0, 0.0]),
        ({"shape": "plane", "size_mm": [4000, 3000]}, [4000.0, 3000.0, 10.0]),
    ],
)
def test_new_shapes_fail_when_blender_reports_the_wrong_size(
    args: dict[str, object], reported: list[float], tmp_path: Path
) -> None:
    with FakeBlender(ok(created(reported))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_object", name="t", **args)
    assert failed


@pytest.mark.parametrize(
    "args",
    [
        {"shape": "sphere"},
        {"shape": "sphere", "diameter_mm": 0},
        {"shape": "sphere", "diameter_mm": 220, "height_mm": 220},
        {"shape": "sphere", "diameter_mm": 220, "size_mm": TABLE_MM},
        {"shape": "plane"},
        {"shape": "plane", "size_mm": TABLE_MM},
        {"shape": "plane", "size_mm": [4000, 0]},
        {"shape": "plane", "size_mm": [4000, 3000], "diameter_mm": 80},
        {"shape": "plane", "size_mm": [4000, 3000], "height_mm": 80},
        {"shape": "box", "size_mm": [1200, 750]},
        {"shape": "cylinder", "diameter_mm": 80, "height_mm": 300, "size_mm": [1200, 750]},
        {"shape": "cone", "diameter_mm": 80},
    ],
)
def test_new_shapes_reject_arguments_that_do_not_match_before_calling_blender(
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


def posed(location: list[float], rotation: list[float]) -> dict[str, object]:
    return {
        "name": "table",
        "parent_name": None,
        "label": "table",
        "dimensions_mm": TABLE_MM,
        "location_mm": location,
        "rotation_deg": rotation,
    }


def test_move_object_sends_millimetres_and_returns_the_readback(tmp_path: Path) -> None:
    readback = posed([500.0, -250.0, 100.0], [0.0, 0.0, 0.0])
    with FakeBlender(ok(readback)) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "move_object",
            name="table",
            location_mm=[500, -250, 100],
        )
    assert not failed
    assert data == readback
    assert "def move_object" in fake.requests[0]["code"]
    assert "'location_mm': (500.0, -250.0, 100.0)" in fake.requests[0]["code"]


def test_move_object_fails_when_blender_reports_another_position(tmp_path: Path) -> None:
    with FakeBlender(ok(posed([5000.0, -2500.0, 1000.0], [0.0, 0.0, 0.0]))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "move_object",
            name="table",
            location_mm=[500, -250, 100],
        )
    assert failed


def test_rotate_object_sends_degrees_and_returns_the_readback(tmp_path: Path) -> None:
    readback = posed([0.0, 0.0, 0.0], [10.0, 20.0, 30.0])
    with FakeBlender(ok(readback)) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "rotate_object",
            name="table",
            rotation_deg=[10, 20, 30],
        )
    assert not failed
    assert data == readback
    assert "def rotate_object" in fake.requests[0]["code"]
    assert "'rotation_deg': (10.0, 20.0, 30.0)" in fake.requests[0]["code"]


def test_rotate_object_fails_when_blender_reports_another_rotation(tmp_path: Path) -> None:
    with FakeBlender(ok(posed([0.0, 0.0, 0.0], [0.0, 0.0, 0.0]))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "rotate_object", name="table", rotation_deg=[0, 0, 30]
        )
    assert failed


def test_rotate_object_accepts_the_same_angle_a_full_turn_away(tmp_path: Path) -> None:
    with FakeBlender(ok(posed([0.0, 0.0, 0.0], [0.0, 0.0, -180.0]))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "rotate_object", name="table", rotation_deg=[0, 0, 180]
        )
    assert not failed


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("move_object", {"name": "", "location_mm": [0, 0, 0]}),
        ("rotate_object", {"name": "", "rotation_deg": [0, 0, 0]}),
        ("move_object", {"name": "t", "location_mm": [1e999, 0, 0]}),
        ("rotate_object", {"name": "t", "rotation_deg": [0, 0, 1e999]}),
        ("move_object", {"name": "t", "location_mm": [0, 0]}),
    ],
)
def test_edits_reject_bad_arguments_before_calling_blender(
    tool: str, args: dict[str, object], tmp_path: Path
) -> None:
    with FakeBlender(ok(posed([0.0, 0.0, 0.0], [0.0, 0.0, 0.0]))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), tool, **args)
    assert failed
    assert fake.requests == []


def test_delete_object_sends_the_name_and_reports_what_went(tmp_path: Path) -> None:
    report = {"deleted": ["top"], "kept": ["leg"]}
    with FakeBlender(ok(report)) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "delete_object", name="top")
    assert not failed
    assert data == report
    assert "def delete_object" in fake.requests[0]["code"]
    assert (
        "result = delete_object(**{'name': 'top', 'with_children': False})"
        in (fake.requests[0]["code"])
    )


def test_delete_object_can_take_the_children_too(tmp_path: Path) -> None:
    report = {"deleted": ["leg", "top"], "kept": []}
    with FakeBlender(ok(report)) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path), "delete_object", name="top", with_children=True
        )
    assert not failed
    assert data == report
    assert "'with_children': True" in fake.requests[0]["code"]


def test_delete_object_rejects_an_empty_name_before_calling_blender(tmp_path: Path) -> None:
    with FakeBlender(ok({"deleted": [], "kept": []})) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "delete_object", name="")
    assert failed
    assert fake.requests == []


def test_clear_scene_reports_what_it_removed(tmp_path: Path) -> None:
    report = {"removed": ["cam", "table"], "remaining": 0}
    with FakeBlender(ok(report)) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "clear_scene")
    assert not failed
    assert data == report
    assert "def clear_scene" in fake.requests[0]["code"]
    assert "result = clear_scene(**{})" in fake.requests[0]["code"]


def test_clear_scene_fails_when_objects_remain(tmp_path: Path) -> None:
    with FakeBlender(ok({"removed": ["table"], "remaining": 1})) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "clear_scene")
    assert failed


@pytest.mark.parametrize("tool", ["move_object", "rotate_object", "delete_object", "clear_scene"])
def test_instructions_mention_the_edit_tools(tool: str, tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert tool in server.instructions


def test_instructions_warn_that_clearing_cannot_be_undone(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    clearing = server.instructions[server.instructions.index("clear_scene") :]
    assert "cannot be undone" in clearing
    assert "list_objects" in clearing
