import math
from collections.abc import Callable
from typing import Any

import bpy
import pytest

from blender_lab.blender_side.objects import (
    clear_scene,
    create_box,
    create_cylinder,
    create_plane,
    create_sphere,
    delete_object,
    move_object,
    rotate_object,
)

TABLE_MM = (1200, 750, 740)


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def test_table_reads_back_its_real_size_in_millimetres() -> None:
    info = create_box("table", TABLE_MM, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx(TABLE_MM)
    obj = bpy.data.objects[info["name"]]
    assert tuple(obj.dimensions) == pytest.approx((1.2, 0.75, 0.74))
    assert tuple(obj.scale) == (1, 1, 1)


def test_box_stands_on_its_location_with_the_origin_at_the_base_centre() -> None:
    info = create_box("table", TABLE_MM, (0, 0, 100))
    obj = bpy.data.objects[info["name"]]
    corners = [obj.matrix_world @ v.co for v in obj.data.vertices]
    assert min(c.z for c in corners) == pytest.approx(0.1)
    assert max(c.z for c in corners) == pytest.approx(0.84)
    assert (min(c.x for c in corners) + max(c.x for c in corners)) / 2 == pytest.approx(0)


def test_location_round_trips_in_millimetres() -> None:
    info = create_box("table", TABLE_MM, (500, -250, 100))
    assert info["location_mm"] == pytest.approx((500, -250, 100))
    assert tuple(bpy.data.objects[info["name"]].location) == pytest.approx((0.5, -0.25, 0.1))


def test_millimetre_scene_units_still_read_back_millimetres() -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    info = create_box("table", TABLE_MM, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx(TABLE_MM)
    assert bpy.data.objects[info["name"]].dimensions.x == pytest.approx(1200)


def test_a_repeated_name_returns_the_name_blender_assigned() -> None:
    first = create_box("table", TABLE_MM, (0, 0, 0))
    second = create_box("table", TABLE_MM, (0, 0, 0))
    assert first["name"] == "table"
    assert second["name"] == "table.001"


def test_cylinder_reads_back_diameter_and_height_in_millimetres() -> None:
    info = create_cylinder("pipe", 80, 300, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx((80, 80, 300))
    obj = bpy.data.objects[info["name"]]
    assert tuple(obj.dimensions) == pytest.approx((0.08, 0.08, 0.3))
    assert tuple(obj.scale) == (1, 1, 1)


def test_cylinder_stands_on_its_location_with_the_origin_at_the_base_centre() -> None:
    info = create_cylinder("pipe", 80, 300, (100, -50, 20))
    obj = bpy.data.objects[info["name"]]
    corners = [obj.matrix_world @ v.co for v in obj.data.vertices]
    assert min(c.z for c in corners) == pytest.approx(0.02)
    assert max(c.z for c in corners) == pytest.approx(0.32)
    assert (min(c.x for c in corners) + max(c.x for c in corners)) / 2 == pytest.approx(0.1)
    assert info["location_mm"] == pytest.approx((100, -50, 20))


def world_corners(name: str) -> list[Any]:
    obj: Any = bpy.data.objects[name]
    return [obj.matrix_world @ v.co for v in obj.data.vertices]


def test_sphere_reads_back_its_diameter_on_every_axis() -> None:
    info = create_sphere("ball", 220, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx((220, 220, 220))
    obj = bpy.data.objects[info["name"]]
    assert tuple(obj.dimensions) == pytest.approx((0.22, 0.22, 0.22))
    assert tuple(obj.scale) == (1, 1, 1)


def test_sphere_rests_on_its_location_with_the_origin_at_its_bottom() -> None:
    info = create_sphere("ball", 220, (300, -100, 50))
    corners = world_corners(info["name"])
    assert min(c.z for c in corners) == pytest.approx(0.05)
    assert max(c.z for c in corners) == pytest.approx(0.27)
    assert (min(c.x for c in corners) + max(c.x for c in corners)) / 2 == pytest.approx(0.3)
    assert (min(c.y for c in corners) + max(c.y for c in corners)) / 2 == pytest.approx(-0.1)
    assert info["location_mm"] == pytest.approx((300, -100, 50))


def test_sphere_vertices_all_lie_on_its_surface() -> None:
    info = create_sphere("ball", 220, (0, 0, 0))
    centre_z = 0.11
    for c in world_corners(info["name"]):
        assert math.dist((c.x, c.y, c.z), (0, 0, centre_z)) == pytest.approx(0.11)


def test_plane_reads_back_its_size_and_no_height() -> None:
    info = create_plane("floor", (4000, 3000), (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx((4000, 3000, 0), abs=1e-3)
    obj = bpy.data.objects[info["name"]]
    assert len(obj.data.polygons) == 1
    assert obj.data.polygons[0].normal.z == pytest.approx(1)


def test_plane_lies_flat_at_its_location_with_the_origin_at_its_centre() -> None:
    info = create_plane("floor", (4000, 3000), (500, 250, 10))
    corners = world_corners(info["name"])
    assert {round(c.z, 6) for c in corners} == {0.01}
    assert (min(c.x for c in corners), max(c.x for c in corners)) == pytest.approx((-1.5, 2.5))
    assert (min(c.y for c in corners), max(c.y for c in corners)) == pytest.approx((-1.25, 1.75))


def test_new_shapes_keep_millimetres_in_a_millimetre_scene() -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    ball = create_sphere("ball", 220, (0, 0, 0))
    floor = create_plane("floor", (4000, 3000), (0, 0, 0))
    assert ball["dimensions_mm"] == pytest.approx((220, 220, 220))
    assert floor["dimensions_mm"] == pytest.approx((4000, 3000, 0), abs=1e-3)
    assert bpy.data.objects[ball["name"]].dimensions.x == pytest.approx(220)


def test_new_shapes_take_a_parent_and_a_label() -> None:
    floor = create_plane("floor", (4000, 3000), (0, 0, 0))
    ball = create_sphere("ball", 220, (0, 0, 0), parent_name=floor["name"], label="ball")
    assert ball["parent_name"] == floor["name"]
    assert bpy.data.objects[ball["name"]]["label"] == "ball"


def test_a_child_is_parented_and_keeps_its_world_position() -> None:
    top = create_box("top", TABLE_MM, (1000, 0, 700))
    leg = create_box("leg", (50, 50, 700), (1200, 100, 0), parent_name=top["name"])
    child = bpy.data.objects[leg["name"]]
    assert child.parent is bpy.data.objects[top["name"]]
    assert leg["parent_name"] == top["name"]
    assert leg["location_mm"] == pytest.approx((1200, 100, 0))
    assert tuple(child.matrix_world.translation) == pytest.approx((1.2, 0.1, 0))
    assert leg["dimensions_mm"] == pytest.approx((50, 50, 700))


def test_a_cylinder_can_be_parented_too() -> None:
    top = create_box("top", TABLE_MM, (0, 0, 700))
    leg = create_cylinder("leg", 50, 700, (100, 0, 0), parent_name=top["name"])
    assert bpy.data.objects[leg["name"]].parent is bpy.data.objects[top["name"]]


def test_a_missing_parent_is_an_error_and_leaves_no_object_behind() -> None:
    with pytest.raises(ValueError, match="ghost"):
        create_box("leg", (50, 50, 700), (0, 0, 0), parent_name="ghost")
    assert "leg" not in bpy.data.objects


def test_an_unparented_object_reports_no_parent() -> None:
    assert create_box("top", TABLE_MM, (0, 0, 0))["parent_name"] is None


def test_a_label_is_stored_as_a_custom_property_and_reported() -> None:
    info = create_box("top", TABLE_MM, (0, 0, 0), label="table")
    assert info["label"] == "table"
    assert bpy.data.objects[info["name"]]["label"] == "table"


def test_parts_and_their_parent_carry_separate_labels() -> None:
    top = create_box("top", TABLE_MM, (0, 0, 0), label="table")
    leg = create_cylinder("leg", 50, 700, (0, 0, 0), parent_name=top["name"], label="table_leg")
    assert bpy.data.objects[leg["name"]]["label"] == "table_leg"
    assert bpy.data.objects[top["name"]]["label"] == "table"


def test_an_unlabelled_object_has_no_label_property() -> None:
    info = create_box("top", TABLE_MM, (0, 0, 0))
    assert info["label"] is None
    assert "label" not in bpy.data.objects[info["name"]]


def _table_with_leg() -> None:
    create_box("top", (1500, 800, 30), (0, 0, 720), label="table")
    create_box("leg", (50, 50, 720), (700, 375, 0), parent_name="top", label="table_leg")


def test_a_move_reads_back_the_new_world_position_in_millimetres() -> None:
    create_box("table", TABLE_MM, (0, 0, 0), label="table")
    info = move_object("table", (500, -250, 100))
    assert info["location_mm"] == pytest.approx((500, -250, 100))
    assert info["dimensions_mm"] == pytest.approx(TABLE_MM)
    assert info["rotation_deg"] == pytest.approx((0, 0, 0))
    assert info["name"] == "table"
    assert info["parent_name"] is None
    assert info["label"] == "table"
    assert bpy.data.objects["table"].location.to_tuple() == pytest.approx((0.5, -0.25, 0.1))


def test_children_follow_when_their_parent_moves() -> None:
    _table_with_leg()
    move_object("top", (1000, 0, 720))
    leg = bpy.data.objects["leg"]
    assert leg.matrix_world.translation.to_tuple() == pytest.approx((1.7, 0.375, 0))
    assert leg.parent is bpy.data.objects["top"]


def test_moving_a_child_sets_its_world_position_and_leaves_the_parent() -> None:
    _table_with_leg()
    info = move_object("leg", (-700, -375, 0))
    assert info["location_mm"] == pytest.approx((-700, -375, 0), abs=1e-3)
    assert info["parent_name"] == "top"
    assert bpy.data.objects["top"].location.to_tuple() == pytest.approx((0, 0, 0.72))


def test_a_rotation_reads_back_in_degrees_and_keeps_location_and_scale() -> None:
    create_box("box", (100, 50, 10), (500, -250, 100))
    bpy.data.objects["box"].scale = (2, 1, 1)
    bpy.context.view_layer.update()
    info = rotate_object("box", (10, 20, 45))
    assert info["rotation_deg"] == pytest.approx((10, 20, 45))
    assert info["location_mm"] == pytest.approx((500, -250, 100))
    assert bpy.data.objects["box"].scale.to_tuple() == pytest.approx((2, 1, 1))


def test_children_turn_with_their_parent() -> None:
    _table_with_leg()
    rotate_object("top", (0, 0, 90))
    leg = bpy.data.objects["leg"]
    assert leg.matrix_world.translation.to_tuple() == pytest.approx((-0.375, 0.7, 0), abs=1e-6)
    assert math.degrees(leg.matrix_world.to_euler("XYZ").z) == pytest.approx(90)


def test_a_rotation_is_absolute_not_added() -> None:
    create_box("box", (100, 50, 10), (0, 0, 0))
    rotate_object("box", (0, 0, 30))
    assert rotate_object("box", (0, 0, 30))["rotation_deg"] == pytest.approx((0, 0, 30))


def test_an_equivalent_rotation_reads_back_as_requested() -> None:
    create_box("box", (100, 50, 10), (0, 0, 0))
    assert rotate_object("box", (0, 120, 0))["rotation_deg"] == pytest.approx((0, 120, 0))


def test_rotating_a_child_sets_its_world_rotation() -> None:
    _table_with_leg()
    rotate_object("top", (0, 0, 90))
    info = rotate_object("leg", (0, 0, 0))
    assert info["rotation_deg"] == pytest.approx((0, 0, 0), abs=1e-4)
    assert info["location_mm"] == pytest.approx((-375, 700, 0), abs=1e-3)


def test_edits_read_millimetres_at_millimetre_scene_units() -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    create_box("table", TABLE_MM, (0, 0, 0))
    assert move_object("table", (500, 0, 0))["location_mm"] == pytest.approx((500, 0, 0))
    assert bpy.data.objects["table"].location.x == pytest.approx(500)
    info = rotate_object("table", (0, 0, 90))
    assert info["location_mm"] == pytest.approx((500, 0, 0))
    assert info["dimensions_mm"] == pytest.approx(TABLE_MM)


@pytest.mark.parametrize("edit", [move_object, rotate_object])
def test_editing_an_unknown_object_is_an_error(edit: Callable[..., dict[str, Any]]) -> None:
    with pytest.raises(ValueError, match="'ghost' does not exist"):
        edit("ghost", (0, 0, 0))


def _world(name: str) -> tuple[float, ...]:
    return bpy.data.objects[name].matrix_world.translation.to_tuple()


def test_deleting_a_parent_keeps_its_children_where_they_are() -> None:
    _table_with_leg()
    create_box("leg2", (50, 50, 720), (-700, 375, 0), parent_name="top")
    rotate_object("top", (0, 0, 30))
    before = {name: _world(name) for name in ("leg", "leg2")}
    result = delete_object("top")
    assert result == {"deleted": ["top"], "kept": ["leg", "leg2"]}
    assert "top" not in bpy.data.objects
    for name, location in before.items():
        assert bpy.data.objects[name].parent is None
        assert _world(name) == pytest.approx(location, abs=1e-6)
    assert math.degrees(bpy.data.objects["leg"].matrix_world.to_euler("XYZ").z) == pytest.approx(30)


def test_deleting_with_children_removes_every_descendant() -> None:
    _table_with_leg()
    create_box("foot", (60, 60, 10), (700, 375, 0), parent_name="leg")
    create_box("chair", (450, 500, 450), (0, -800, 0))
    result = delete_object("top", with_children=True)
    assert result == {"deleted": ["foot", "leg", "top"], "kept": []}
    assert [obj.name for obj in bpy.context.scene.objects] == ["chair"]


def test_deleting_a_middle_object_keeps_only_its_own_children() -> None:
    _table_with_leg()
    create_box("foot", (60, 60, 10), (700, 375, 0), parent_name="leg")
    assert delete_object("leg") == {"deleted": ["leg"], "kept": ["foot"]}
    assert bpy.data.objects["foot"].parent is None
    assert "top" in bpy.data.objects


def test_deleting_removes_mesh_data_left_without_users() -> None:
    create_box("table", TABLE_MM, (0, 0, 0))
    delete_object("table")
    assert "table" not in bpy.data.meshes


def test_deleting_keeps_mesh_data_another_object_still_uses() -> None:
    create_box("table", TABLE_MM, (0, 0, 0))
    copy = bpy.data.objects.new("copy", bpy.data.objects["table"].data)
    bpy.context.scene.collection.objects.link(copy)
    delete_object("table")
    assert "table" in bpy.data.meshes
    assert copy.data is bpy.data.meshes["table"]


def test_deleting_a_camera_removes_its_camera_data() -> None:
    camera = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.scene.collection.objects.link(camera)
    assert delete_object("cam") == {"deleted": ["cam"], "kept": []}
    assert "cam" not in bpy.data.cameras


def test_deleting_an_unknown_object_is_an_error() -> None:
    with pytest.raises(ValueError, match="'ghost' does not exist"):
        delete_object("ghost")


def _furnished_scene() -> None:
    _table_with_leg()
    scene = bpy.context.scene
    camera = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    light = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    empty = bpy.data.objects.new("marker", None)
    for obj in (camera, light, empty):
        scene.collection.objects.link(obj)
    scene.camera = camera


def test_clearing_leaves_the_scene_empty() -> None:
    _furnished_scene()
    result = clear_scene()
    assert result == {"removed": ["cam", "leg", "marker", "sun", "top"], "remaining": 0}
    assert list(bpy.context.scene.objects) == []
    assert bpy.context.scene.camera is None


def test_clearing_removes_data_left_without_users() -> None:
    _furnished_scene()
    clear_scene()
    assert list(bpy.data.meshes) == []
    assert list(bpy.data.cameras) == []
    assert list(bpy.data.lights) == []


def test_clearing_keeps_the_scene_settings() -> None:
    scene = bpy.context.scene
    scene.unit_settings.scale_length = 0.001
    scene.render.resolution_x, scene.render.resolution_y = 1234, 567
    scene.render.engine = "CYCLES"
    world = bpy.data.worlds.new("studio")
    scene.world = world
    _furnished_scene()
    clear_scene()
    assert scene.unit_settings.scale_length == pytest.approx(0.001)
    assert (scene.render.resolution_x, scene.render.resolution_y) == (1234, 567)
    assert scene.render.engine == "CYCLES"
    assert scene.world is world


def test_clearing_an_empty_scene_is_fine() -> None:
    assert clear_scene() == {"removed": [], "remaining": 0}
