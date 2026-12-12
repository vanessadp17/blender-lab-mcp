import math

import bpy
import pytest

from blender_lab.blender_side.inspect import get_object, list_objects
from blender_lab.blender_side.objects import create_box, create_cylinder

TABLE_MM = (1500, 800, 750)


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def test_an_empty_scene_lists_no_objects() -> None:
    assert list_objects() == {"objects": []}


def test_objects_list_their_type_parent_and_label() -> None:
    create_box("top", (1500, 800, 30), (0, 0, 720), label="table")
    create_box("leg", (50, 50, 720), (700, 375, 0), parent_name="top", label="leg")
    assert list_objects()["objects"] == [
        {"name": "leg", "type": "MESH", "parent_name": "top", "label": "leg"},
        {"name": "top", "type": "MESH", "parent_name": None, "label": "table"},
    ]


def test_objects_are_sorted_by_name() -> None:
    for name in ("c", "a", "b"):
        create_box(name, (10, 10, 10), (0, 0, 0))
    assert [o["name"] for o in list_objects()["objects"]] == ["a", "b", "c"]


def test_cameras_and_unlabelled_objects_are_listed() -> None:
    camera = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.scene.collection.objects.link(camera)
    assert list_objects()["objects"] == [
        {"name": "cam", "type": "CAMERA", "parent_name": None, "label": None},
    ]


def test_objects_outside_the_scene_are_not_listed() -> None:
    bpy.data.objects.new("orphan", bpy.data.meshes.new("orphan"))
    assert list_objects() == {"objects": []}


def test_get_object_reads_back_the_size_and_location_create_box_reported() -> None:
    created = create_box("table", TABLE_MM, (500, -250, 100), label="table")
    info = get_object("table")
    assert info["dimensions_mm"] == pytest.approx(created["dimensions_mm"])
    assert info["dimensions_mm"] == pytest.approx(TABLE_MM)
    assert info["location_mm"] == pytest.approx((500, -250, 100))
    assert info["rotation_deg"] == pytest.approx((0, 0, 0))
    assert info["name"] == "table"
    assert info["type"] == "MESH"
    assert info["parent_name"] is None
    assert info["label"] == "table"


def test_get_object_reads_back_a_cylinder() -> None:
    created = create_cylinder("pipe", 80, 300, (0, 0, 20))
    assert get_object("pipe")["dimensions_mm"] == pytest.approx(created["dimensions_mm"])


def test_get_object_reports_rotation_in_degrees() -> None:
    create_box("box", (100, 50, 10), (0, 0, 0))
    bpy.data.objects["box"].rotation_euler = (math.radians(10), math.radians(20), math.radians(90))
    bpy.context.view_layer.update()
    assert get_object("box")["rotation_deg"] == pytest.approx((10, 20, 90))


def test_get_object_reports_a_child_in_world_space_after_its_parent_moves() -> None:
    create_box("top", (1500, 800, 30), (0, 0, 720))
    create_box("leg", (50, 50, 720), (700, 375, 0), parent_name="top")
    top = bpy.data.objects["top"]
    top.location.x += 1.0
    top.rotation_euler.z = math.radians(90)
    bpy.context.view_layer.update()
    leg = get_object("leg")
    assert leg["parent_name"] == "top"
    assert leg["location_mm"] == pytest.approx((1000 - 375, 700, 0), abs=1e-3)
    assert leg["rotation_deg"] == pytest.approx((0, 0, 90))
    assert leg["dimensions_mm"] == pytest.approx((50, 50, 720))


def test_get_object_reads_millimetres_at_millimetre_scene_units() -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    create_box("table", TABLE_MM, (500, 0, 0))
    info = get_object("table")
    assert info["dimensions_mm"] == pytest.approx(TABLE_MM)
    assert info["location_mm"] == pytest.approx((500, 0, 0))


def test_get_object_fails_for_an_unknown_name() -> None:
    with pytest.raises(ValueError, match="'ghost' does not exist"):
        get_object("ghost")
