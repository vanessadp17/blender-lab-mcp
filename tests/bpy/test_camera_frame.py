import json
from typing import Any

import bpy
import pytest
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from pydantic import TypeAdapter

from syren.blender_side.camera import (
    check_cameras,
    create_camera,
    pose_camera,
    restore_camera,
)
from syren.blender_side.inspect import list_cameras
from syren.optics import Camera, Crop, Frame, reframe

FULL = {"sensor_width_mm": 9.6, "resolution_px": [64, 48], "crop": None}
SQUARE = {"sensor_width_mm": 9.6, "resolution_px": [64, 48], "crop": {"aspect_ratio": 1}}


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def full_phone(**extra: Any) -> dict[str, Any]:
    optics: dict[str, Any] = {
        "focal_length_mm": 6.9,
        "sensor_width_mm": 9.6,
        "resolution_px": (64, 48),
    }
    return create_camera("phone", (0, -3000, 500), look_at_mm=(0, 0, 500), **(optics | extra))


def square_phone(**extra: Any) -> dict[str, Any]:
    return full_phone(sensor_width_mm=7.2, resolution_px=(48, 48), frame=SQUARE, **extra)


def frame() -> dict[str, Any]:
    return check_cameras(cameras=["phone"], targets=[])["cameras"]["phone"]["frame"]


def near(expected: dict[str, Any]) -> dict[str, Any]:
    return expected | {"sensor_width_mm": pytest.approx(expected["sensor_width_mm"])}


def test_a_camera_without_a_crop_is_its_own_full_frame() -> None:
    assert full_phone()["frame"] == near(FULL)
    assert frame() == near(FULL)


def test_a_cropped_camera_remembers_its_full_frame() -> None:
    info = square_phone()
    assert info["resolution_px"] == [48, 48]
    assert info["frame"] == near(SQUARE)
    assert frame() == near(SQUARE)


def test_moving_or_zooming_a_cropped_camera_keeps_its_frame() -> None:
    square_phone()
    pose_camera("phone", location_mm=(0, -2000, 500))
    assert pose_camera("phone", focal_length_mm=12)["frame"] == near(SQUARE)


def test_another_sensor_without_a_frame_ends_the_crop() -> None:
    square_phone()
    info = pose_camera("phone", sensor_width_mm=9.6, resolution_px=(64, 48))
    assert info["frame"] == near(FULL)


def test_a_camera_can_be_cropped_later() -> None:
    full_phone()
    info = pose_camera("phone", sensor_width_mm=7.2, resolution_px=(48, 48), frame=SQUARE)
    assert info["frame"] == near(SQUARE)


def test_restoring_a_camera_brings_its_frame_back() -> None:
    square_phone()
    before = pose_camera("phone", sensor_width_mm=9.6, resolution_px=(64, 48))["previous"]
    restore_camera("phone", json.loads(json.dumps(before)))
    assert frame() == near(SQUARE)


def test_a_sensor_changed_by_hand_is_the_full_frame() -> None:
    square_phone()
    data: Any = bpy.data.objects["phone"].data
    data.sensor_width = 5
    changed = {"sensor_width_mm": 5, "resolution_px": [48, 48], "crop": None}
    assert frame() == near(changed)


def test_checking_cameras_reads_the_profile_and_lens_of_each() -> None:
    full_phone(profile="pixel", lens="tele", mode="48mp")
    found = check_cameras(cameras=["phone", "ghost"], targets=[])["cameras"]
    assert found.keys() == {"phone"}
    assert (found["phone"]["profile"], found["phone"]["lens"]) == ("pixel", "tele")
    assert found["phone"]["mode"] == "48mp"
    assert found["phone"]["focal_length_mm"] == pytest.approx(6.9)


def test_a_camera_made_by_hand_takes_the_size_of_the_scene() -> None:
    bpy.context.scene.collection.objects.link(
        bpy.data.objects.new("phone", bpy.data.cameras.new("phone"))
    )
    bpy.context.scene.render.resolution_x = 320
    bpy.context.scene.render.resolution_y = 200
    assert frame() == {"sensor_width_mm": 36, "resolution_px": [320, 200], "crop": None}


@pytest.mark.parametrize("crop", [{"aspect_ratio": [16, 9]}, {"size_px": [20, 40]}])
@pytest.mark.parametrize("later", [False, True])
def test_a_target_lands_at_its_offset_in_the_cropped_image(
    crop: dict[str, Any], later: bool
) -> None:
    whole = Camera(focal_length_mm=6.9, frame=Frame(sensor_width_mm=9.6, resolution_px=(64, 48)))
    fields, _ = reframe({"crop": TypeAdapter(Crop).validate_python(crop)}, whole)
    if later:
        full_phone(frame_offset_pct=(70, 50))
        info = pose_camera("phone", **fields)
    else:
        info = full_phone(frame_offset_pct=(70, 50), **fields)
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = info[
        "resolution_px"
    ]
    x, y, _ = world_to_camera_view(
        bpy.context.scene, bpy.data.objects["phone"], Vector((0, 0, 0.5))
    )
    assert ((x - 0.5) * 200, (y - 0.5) * 200) == pytest.approx((70, 50), abs=1e-3)
    assert info["frame_offset_pct"] == pytest.approx((70, 50), abs=1e-3)


def test_listed_cameras_show_the_full_frame_and_the_crop() -> None:
    square_phone()
    assert list_cameras()["cameras"][0]["frame"] == near(SQUARE)
