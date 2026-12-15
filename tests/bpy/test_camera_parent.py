import json
import math
from typing import Any

import bpy
import pytest

from syren.blender_side.camera import (
    check_cameras,
    create_camera,
    pose_camera,
    restore_camera,
)
from syren.blender_side.inspect import list_cameras
from syren.blender_side.objects import create_box

PHONE = {"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": (4000, 3000)}


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    rig = bpy.data.objects.new("rig", None)
    bpy.context.scene.collection.objects.link(rig)
    rig.location = (1.0, 2.0, 0.5)
    rig.rotation_euler = (0.0, 0.0, math.radians(30))
    bpy.context.view_layer.update()


def phone(**extra: Any) -> dict[str, Any]:
    return create_camera("phone", location_mm=(0, -3000, 1500), **PHONE, **extra)


def world_mm(name: str) -> tuple[float, ...]:
    bpy.context.view_layer.update()
    return tuple(1000 * value for value in bpy.data.objects[name].matrix_world.translation)


def world_values(name: str) -> list[float]:
    bpy.context.view_layer.update()
    return [value for row in bpy.data.objects[name].matrix_world for value in row]


def test_a_camera_made_with_a_parent_stands_at_its_world_location() -> None:
    info = phone(parent_name="rig", look_at_mm=(0, 0, 500))
    assert bpy.data.objects["phone"].parent == bpy.data.objects["rig"]
    assert world_mm("phone") == pytest.approx((0, -3000, 1500), abs=1e-2)
    assert info["parent_name"] == "rig"
    assert info["location_mm"] == pytest.approx((0, -3000, 1500), abs=1e-2)


def test_a_camera_made_with_a_parent_follows_it() -> None:
    phone(parent_name="rig", look_at_mm=(0, 0, 500))
    before = world_mm("phone")
    bpy.data.objects["rig"].location.x += 1.0
    assert world_mm("phone") == pytest.approx((before[0] + 1000, before[1], before[2]), abs=1e-2)


def test_a_camera_without_a_parent_reports_none() -> None:
    assert phone()["parent_name"] is None


def test_a_missing_parent_is_an_error_before_a_camera_is_made() -> None:
    with pytest.raises(ValueError, match="parent object 'nope' does not exist"):
        phone(parent_name="nope")
    assert "phone" not in bpy.data.objects
    assert not bpy.data.cameras


def test_parenting_keeps_the_world_pose() -> None:
    phone(look_at_mm=(0, 0, 500))
    before = world_values("phone")
    info = pose_camera("phone", parent_name="rig")
    assert info["parent_name"] == "rig"
    assert world_values("phone") == pytest.approx(before, abs=1e-5)


def test_a_parented_camera_with_a_new_location_is_placed_in_the_world() -> None:
    phone(look_at_mm=(0, 0, 500))
    info = pose_camera("phone", parent_name="rig", location_mm=(2000, -2000, 1000))
    assert world_mm("phone") == pytest.approx((2000, -2000, 1000), abs=1e-2)
    assert info["frame_offset_pct"] == pytest.approx((0, 0), abs=0.01)


def test_an_empty_parent_name_removes_the_parent_and_keeps_the_world_pose() -> None:
    phone(parent_name="rig", look_at_mm=(0, 0, 500))
    before = world_values("phone")
    info = pose_camera("phone", parent_name="")
    assert bpy.data.objects["phone"].parent is None
    assert info["parent_name"] is None
    assert world_values("phone") == pytest.approx(before, abs=1e-5)


def test_leaving_the_parent_out_keeps_it() -> None:
    phone(parent_name="rig", look_at_mm=(0, 0, 500))
    info = pose_camera("phone", location_mm=(500, -500, 800))
    assert info["parent_name"] == "rig"
    assert bpy.data.objects["phone"].parent == bpy.data.objects["rig"]


def test_a_missing_parent_leaves_the_camera_as_it_was() -> None:
    phone(look_at_mm=(0, 0, 500))
    before = world_values("phone")
    with pytest.raises(ValueError, match="parent object 'nope' does not exist"):
        pose_camera("phone", parent_name="nope", location_mm=(5000, 0, 0))
    assert bpy.data.objects["phone"].parent is None
    assert world_values("phone") == pytest.approx(before, abs=1e-6)


def stored(obj: Any) -> dict[str, Any]:
    return {key: getattr(value, "to_list", lambda v=value: v)() for key, value in obj.items()}


def untouched_by(parent_name: str, message: str) -> None:
    obj: Any = bpy.data.objects["phone"]
    before = (world_values("phone"), obj.data.lens, stored(obj))
    with pytest.raises(ValueError, match=message):
        pose_camera("phone", parent_name=parent_name, location_mm=(5000, 0, 0), focal_length_mm=20)
    assert obj.parent is None
    assert world_values("phone") == pytest.approx(before[0], abs=1e-6)
    assert (obj.data.lens, stored(obj)) == before[1:]


def test_a_camera_cannot_be_its_own_parent() -> None:
    phone(look_at_mm=(0, 0, 500))
    untouched_by("phone", "cannot be parented to itself")


def test_a_camera_cannot_be_parented_to_its_own_child() -> None:
    phone(look_at_mm=(0, 0, 500))
    child = bpy.data.objects.new("child", None)
    bpy.context.scene.collection.objects.link(child)
    child.parent = bpy.data.objects["phone"]
    untouched_by("child", "is a child of 'phone'")


def test_restore_puts_the_parent_back() -> None:
    phone(parent_name="rig", look_at_mm=(0, 0, 500))
    before = world_values("phone")
    info = pose_camera("phone", parent_name="", location_mm=(0, 0, 3000))
    restore_camera("phone", json.loads(json.dumps(info["previous"])))
    assert bpy.data.objects["phone"].parent == bpy.data.objects["rig"]
    assert world_values("phone") == pytest.approx(before, abs=1e-5)


def test_restore_takes_a_parent_away_again() -> None:
    phone(look_at_mm=(0, 0, 500))
    before = world_values("phone")
    info = pose_camera("phone", parent_name="rig", location_mm=(0, 0, 3000))
    restore_camera("phone", info["previous"])
    assert bpy.data.objects["phone"].parent is None
    assert world_values("phone") == pytest.approx(before, abs=1e-5)


def test_restore_leaves_a_camera_alone_when_its_old_parent_is_gone() -> None:
    phone(parent_name="rig", look_at_mm=(0, 0, 500))
    info = pose_camera("phone", parent_name="")
    bpy.data.objects.remove(bpy.data.objects["rig"])
    restore_camera("phone", info["previous"])
    assert bpy.data.objects["phone"].parent is None


def test_list_cameras_reports_the_parent() -> None:
    phone(parent_name="rig")
    create_camera("loose", location_mm=(0, 0, 0), **PHONE)
    parents = {camera["name"]: camera["parent_name"] for camera in list_cameras()["cameras"]}
    assert parents == {"loose": None, "phone": "rig"}


def test_check_cameras_lists_missing_parents() -> None:
    create_box("box", (100, 100, 100), (0, 0, 0))
    phone()
    parents = [["phone", "rig"], ["phone", "ghost"], ["phone", ""], ["phone", "ghost"]]
    info = check_cameras(cameras=["phone"], targets=[], parents=parents)
    assert info["problems"] == ["parent object 'ghost' does not exist"]


def test_check_cameras_lists_a_camera_parented_to_itself_or_its_child() -> None:
    phone()
    child = bpy.data.objects.new("child", None)
    bpy.context.scene.collection.objects.link(child)
    child.parent = bpy.data.objects["phone"]
    parents = [["phone", "phone"], ["phone", "child"], ["nope", "rig"]]
    info = check_cameras(cameras=["phone", "nope"], targets=[], parents=parents)
    assert info["problems"] == [
        "camera 'nope' does not exist",
        "camera 'phone' cannot be parented to itself",
        "parent object 'child' is a child of 'phone'",
    ]


def test_a_camera_without_a_parent_keeps_exact_stored_values() -> None:
    create_camera(
        "free",
        location_mm=(1234, -3210, 1500),
        look_at_mm=(700, 300, 500),
        frame_offset_pct=(20, 10),
        **PHONE,
    )
    pose_camera("free", parent_name="")
    obj: Any = bpy.data.objects["free"]
    assert obj.rotation_euler[1] == 0.0
    assert list(obj.location) == pytest.approx((1.234, -3.21, 1.5), abs=1e-6)


def test_moving_a_camera_to_another_parent_keeps_its_world_pose() -> None:
    other = bpy.data.objects.new("other", None)
    bpy.context.scene.collection.objects.link(other)
    other.location = (-3.0, 1.0, 2.0)
    other.rotation_euler = (0.1, 0.0, math.radians(40))
    phone(parent_name="rig", look_at_mm=(0, 0, 500))
    before = world_values("phone")
    pose_camera("phone", parent_name="other")
    assert bpy.data.objects["phone"].parent == other
    assert world_values("phone") == pytest.approx(before, abs=1e-5)
