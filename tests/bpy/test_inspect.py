import bpy
import pytest

from blender_lab.blender_side.inspect import list_objects
from blender_lab.blender_side.objects import create_box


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
