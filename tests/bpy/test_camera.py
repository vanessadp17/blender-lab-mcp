import math

import bpy
import pytest

from blender_lab.blender_side.camera import create_camera

PHONE = {"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": (4000, 3000)}


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def test_camera_reads_back_its_real_optics() -> None:
    info = create_camera("phone", location_mm=(0, 0, 1500), **PHONE)
    assert info["focal_length_mm"] == pytest.approx(6.9)
    assert info["sensor_width_mm"] == pytest.approx(9.6)
    assert info["sensor_height_mm"] == pytest.approx(7.2)
    assert info["resolution_px"] == [4000, 3000]
    half = math.degrees(2 * math.atan(9.6 / 2 / 6.9))
    assert info["fov_deg"][0] == pytest.approx(half)


def test_camera_data_matches_the_request() -> None:
    info = create_camera("phone", location_mm=(0, 0, 1500), **PHONE)
    camera = bpy.data.objects[info["name"]].data
    assert camera.lens == pytest.approx(6.9)
    assert camera.sensor_width == pytest.approx(9.6)
    assert camera.sensor_fit == "HORIZONTAL"
    scene = bpy.context.scene
    assert (scene.render.resolution_x, scene.render.resolution_y) == (4000, 3000)
    assert scene.render.resolution_percentage == 100


def test_camera_location_round_trips_in_millimetres() -> None:
    info = create_camera("phone", location_mm=(500, -250, 1500), **PHONE)
    assert info["location_mm"] == pytest.approx((500, -250, 1500))
    obj = bpy.data.objects[info["name"]]
    assert tuple(obj.location) == pytest.approx((0.5, -0.25, 1.5))


def test_the_new_camera_becomes_the_scene_camera() -> None:
    info = create_camera("phone", location_mm=(0, 0, 0), **PHONE)
    assert bpy.context.scene.camera is bpy.data.objects[info["name"]]


def test_millimetre_scene_units_still_read_back_millimetres() -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    info = create_camera("phone", location_mm=(500, 0, 1500), **PHONE)
    assert info["location_mm"] == pytest.approx((500, 0, 1500))
    assert info["focal_length_mm"] == pytest.approx(6.9)
