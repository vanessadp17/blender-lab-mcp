import json
import math
from typing import Any

import bpy
import pytest
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from syren.blender_side.camera import (
    check_cameras,
    create_camera,
    pose_camera,
    restore_camera,
    target_centre,
)
from syren.blender_side.objects import create_box

PHONE = {"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": (4000, 3000)}
TELE = {"focal_length_mm": 15.0, "sensor_width_mm": 4.8, "resolution_px": (3000, 3000)}


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def frame_offset_pct(name: str, point_mm: tuple[float, float, float]) -> tuple[float, float]:
    x, y, _ = world_to_camera_view(
        bpy.context.scene, bpy.data.objects[name], Vector([v / 1000 for v in point_mm])
    )
    return (x - 0.5) * 200, (y - 0.5) * 200


def aimed_phone(**extra: Any) -> dict[str, Any]:
    return create_camera(
        "phone",
        location_mm=(0, -3000, 1500),
        look_at_mm=(0, 0, 500),
        frame_offset_pct=(20, 10),
        **PHONE,
        **extra,
    )


def camera(name: str) -> Any:
    return bpy.data.objects[name]


def properties(name: str) -> dict[str, Any]:
    obj = camera(name)
    return {
        key: value.to_list() if hasattr(value, "to_list") else value for key, value in obj.items()
    }


def test_moving_a_camera_keeps_its_target_at_its_offset() -> None:
    aimed_phone()
    info = pose_camera("phone", location_mm=(2000, -2000, 1000))
    assert info["location_mm"] == pytest.approx((2000, -2000, 1000))
    assert frame_offset_pct("phone", (0, 0, 500)) == pytest.approx((20, 10), abs=1e-3)
    assert info["frame_offset_pct"] == pytest.approx((20, 10), abs=1e-3)
    assert info["focal_length_mm"] == pytest.approx(6.9)


def test_a_new_look_at_point_replaces_the_target_name() -> None:
    box = create_box("box", (400, 400, 400), (0, 0, 0))
    create_camera("phone", location_mm=(0, -3000, 1500), target_name=box["name"], **PHONE)
    info = pose_camera("phone", look_at_mm=(1000, 0, 0), frame_offset_pct=(-50, 0))
    assert frame_offset_pct("phone", (1000, 0, 0)) == pytest.approx((-50, 0), abs=1e-3)
    assert info["target_mm"] == pytest.approx((1000, 0, 0))
    assert "target_name" not in properties("phone")
    assert properties("phone")["target_mm"] == pytest.approx([1000, 0, 0])


def test_a_new_target_object_reports_its_framing() -> None:
    aimed_phone()
    box = create_box("box", (400, 400, 400), (1000, 0, 0))
    info = pose_camera("phone", target_name=box["name"])
    assert info["target_mm"] == pytest.approx((1000, 0, 200))
    assert info["target_fully_in_frame"] is True
    assert info["frame_offset_pct"] == pytest.approx((20, 10), abs=1e-3)
    assert properties("phone")["target_name"] == "box"


def test_a_new_frame_offset_alone_keeps_the_target() -> None:
    aimed_phone()
    pose_camera("phone", frame_offset_pct=(-60, -40))
    assert frame_offset_pct("phone", (0, 0, 500)) == pytest.approx((-60, -40), abs=1e-3)


def test_a_frame_offset_without_any_target_is_an_error() -> None:
    create_camera("phone", location_mm=(0, 0, 1500), **PHONE)
    with pytest.raises(ValueError, match="no target"):
        pose_camera("phone", frame_offset_pct=(10, 10))


def test_an_unaimed_camera_keeps_its_rotation_when_it_moves() -> None:
    create_camera("phone", location_mm=(0, 0, 1500), **PHONE)
    camera("phone").rotation_euler = (1.0, 0.0, 0.5)
    pose_camera("phone", location_mm=(100, 0, 1500))
    assert tuple(camera("phone").rotation_euler) == pytest.approx((1.0, 0.0, 0.5))


def test_new_optics_replace_the_lens_and_the_stored_resolution() -> None:
    aimed_phone(profile="pixel", lens="main")
    scene = bpy.context.scene
    info = pose_camera("phone", **TELE)
    data = camera("phone").data
    assert (data.lens, data.sensor_width, data.sensor_height) == pytest.approx((15, 4.8, 4.8))
    assert info["resolution_px"] == [3000, 3000]
    assert properties("phone")["resolution_px"] == [3000, 3000]
    assert "profile" not in properties("phone")
    assert (scene.render.resolution_x, scene.render.resolution_y) == (4000, 3000)
    assert info["frame_offset_pct"] == pytest.approx((20, 10), abs=1e-3)
    scene.render.resolution_x = 3000
    assert frame_offset_pct("phone", (0, 0, 500)) == pytest.approx((20, 10), abs=1e-3)


def test_one_optic_keeps_the_others() -> None:
    aimed_phone()
    pose_camera("phone", focal_length_mm=12.0)
    data = camera("phone").data
    assert (data.lens, data.sensor_width, data.sensor_height) == pytest.approx((12, 9.6, 7.2))


def test_a_profile_lens_is_stored_with_its_optics() -> None:
    aimed_phone(profile="pixel", lens="main")
    pose_camera("phone", profile="pixel", lens="tele", **TELE)
    assert properties("phone")["lens"] == "tele"


def test_without_new_optics_the_profile_stays() -> None:
    aimed_phone(profile="pixel", lens="main", mode="48mp")
    pose_camera("phone", location_mm=(0, -2000, 1500))
    assert properties("phone")["lens"] == "main"
    assert properties("phone")["mode"] == "48mp"


def test_another_lens_drops_the_mode_until_the_camera_is_restored() -> None:
    aimed_phone(profile="pixel", lens="main", mode="48mp")
    before = pose_camera("phone", profile="pixel", lens="tele", **TELE)["previous"]
    assert "mode" not in properties("phone")
    restore_camera("phone", before)
    assert properties("phone")["mode"] == "48mp"


def test_a_zoom_stays_until_the_optics_change_and_is_restored() -> None:
    zoomed = {"profile": "pixel", "lens": "tele", "zoom": 7, "digital_zoom": 1.4}
    aimed_phone(**zoomed)
    pose_camera("phone", location_mm=(0, -2000, 1500))
    assert properties("phone").items() >= zoomed.items()
    before = pose_camera("phone", focal_length_mm=12)["previous"]
    assert properties("phone").keys().isdisjoint({"zoom", "digital_zoom"})
    pose_camera("phone", **zoomed, **TELE)
    assert properties("phone")["zoom"] == 7
    restore_camera("phone", before)
    assert properties("phone").items() >= zoomed.items()


def test_an_f_number_focuses_on_the_target() -> None:
    aimed_phone()
    info = pose_camera("phone", f_number=2.0)
    dof = camera("phone").data.dof
    assert dof.use_dof
    assert dof.aperture_fstop == pytest.approx(2.0)
    assert info["focus_distance_mm"] == pytest.approx(math.dist((0, -3000, 1500), (0, 0, 500)))


def test_moving_refocuses_on_the_target() -> None:
    aimed_phone(f_number=2.0)
    info = pose_camera("phone", location_mm=(0, -1000, 500))
    assert info["f_number"] == pytest.approx(2.0)
    assert info["focus_distance_mm"] == pytest.approx(1000)


def test_a_focus_distance_beats_the_target() -> None:
    aimed_phone(f_number=2.0)
    info = pose_camera("phone", focus_mm=800)
    assert info["focus_distance_mm"] == pytest.approx(800)
    assert properties("phone")["focus_distance_mm"] == pytest.approx(800)


def test_an_unaimed_camera_keeps_its_focus_when_it_moves() -> None:
    create_camera("phone", location_mm=(0, 0, 1500), f_number=2.8, focus_mm=900, **PHONE)
    info = pose_camera("phone", location_mm=(0, 100, 1500))
    assert info["focus_distance_mm"] == pytest.approx(900)


def test_posing_does_not_change_the_scene_camera() -> None:
    aimed_phone()
    create_camera("other", location_mm=(0, 0, 0), **PHONE)
    pose_camera("phone", location_mm=(0, -2000, 1500))
    assert bpy.context.scene.camera is camera("other")


def test_a_missing_camera_is_an_error() -> None:
    with pytest.raises(ValueError, match="'nope' does not exist"):
        pose_camera("nope", location_mm=(0, 0, 0))


def test_an_object_that_is_not_a_camera_is_an_error() -> None:
    create_box("box", (100, 100, 100), (0, 0, 0))
    with pytest.raises(ValueError, match="'box' is not a camera"):
        pose_camera("box", location_mm=(0, 0, 0))


def test_a_failed_pose_leaves_the_camera_as_it_was() -> None:
    aimed_phone()
    before = (tuple(camera("phone").location), properties("phone"))
    with pytest.raises(ValueError, match="does not exist"):
        pose_camera("phone", location_mm=(5000, 0, 0), target_name="nope")
    assert (tuple(camera("phone").location), properties("phone")) == before


def test_restore_puts_back_what_the_pose_changed() -> None:
    aimed_phone(f_number=2.0, profile="pixel", lens="main")
    obj = camera("phone")
    before = (tuple(obj.location), tuple(obj.rotation_euler), obj.data.lens, properties("phone"))
    box = create_box("box", (400, 400, 400), (1000, 0, 0))
    info = pose_camera("phone", location_mm=(0, 0, 3000), target_name=box["name"], **TELE)
    restore_camera("phone", info["previous"])
    after = (tuple(obj.location), tuple(obj.rotation_euler), obj.data.lens, properties("phone"))
    assert after[3] == before[3]
    assert after[0] == pytest.approx(before[0])
    assert after[1] == pytest.approx(before[1])
    assert after[2] == pytest.approx(before[2])
    assert obj.data.sensor_height == pytest.approx(7.2)
    assert obj.data.dof.use_dof
    assert obj.data.dof.focus_distance == pytest.approx(math.dist((0, -3, 1.5), (0, 0, 0.5)))


def test_restore_turns_depth_of_field_off_again() -> None:
    aimed_phone()
    info = pose_camera("phone", f_number=2.0)
    restore_camera("phone", info["previous"])
    assert not camera("phone").data.dof.use_dof
    assert "f_number" not in properties("phone")


def test_the_previous_state_survives_json() -> None:
    aimed_phone(f_number=2.0, profile="pixel", lens="main")
    info = pose_camera("phone", location_mm=(0, -2000, 1500))
    restore_camera("phone", json.loads(json.dumps(info["previous"])))
    assert tuple(camera("phone").location) == pytest.approx((0, -3, 1.5))


def test_a_camera_made_in_blender_takes_the_scene_resolution() -> None:
    data: Any = bpy.data.cameras.new("plain")
    obj = bpy.data.objects.new("plain", data)
    bpy.context.scene.collection.objects.link(obj)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    info = pose_camera("plain", location_mm=(0, 0, 1000))
    assert info["resolution_px"] == [1600, 900]
    assert data.sensor_height == pytest.approx(data.sensor_width * 900 / 1600)


def test_a_target_object_that_moved_is_followed() -> None:
    box = create_box("box", (400, 400, 400), (0, 0, 0))
    create_camera("phone", location_mm=(0, -3000, 1500), target_name=box["name"], **PHONE)
    bpy.data.objects["box"].location = (1.0, 0, 0)
    bpy.context.view_layer.update()
    info = pose_camera("phone", location_mm=(0, -2000, 1500))
    assert info["target_mm"] == pytest.approx((1000, 0, 200))


def test_a_rotation_turns_the_camera_and_drops_its_target() -> None:
    aimed_phone()
    info = pose_camera("phone", rotation_deg=(90, 0, 45))
    angles = [math.degrees(value) for value in camera("phone").rotation_euler]
    assert angles == pytest.approx([90, 0, 45])
    assert info["target_mm"] is None
    assert not {"target_mm", "frame_offset_pct", "target_name"} & properties("phone").keys()


def test_a_rotated_camera_keeps_its_rotation_when_it_moves() -> None:
    aimed_phone()
    pose_camera("phone", rotation_deg=(80, 0, 10))
    pose_camera("phone", location_mm=(0, 0, 2000))
    angles = [math.degrees(value) for value in camera("phone").rotation_euler]
    assert angles == pytest.approx([80, 0, 10])


def test_a_rotation_keeps_the_focus_distance() -> None:
    aimed_phone(f_number=2.0)
    focus = camera("phone")["focus_distance_mm"]
    info = pose_camera("phone", rotation_deg=(90, 0, 0))
    assert info["focus_distance_mm"] == pytest.approx(focus)


@pytest.mark.parametrize(
    "aim",
    [{"target_name": "box"}, {"look_at_mm": (0, 0, 0)}, {"frame_offset_pct": (10, 0)}],
)
def test_a_rotation_with_another_aim_is_an_error(aim: dict[str, Any]) -> None:
    aimed_phone()
    create_box("box", (100, 100, 100), (0, 0, 0))
    with pytest.raises(ValueError, match="rotation_deg"):
        pose_camera("phone", rotation_deg=(90, 0, 0), **aim)


def test_check_cameras_lists_every_problem() -> None:
    aimed_phone()
    create_box("box", (100, 100, 100), (0, 0, 0))
    info = check_cameras(cameras=["phone", "nope", "box"], targets=["box", "ghost"])
    assert info["problems"] == [
        "camera 'nope' does not exist",
        "'box' is not a camera",
        "target object 'ghost' does not exist",
    ]


def test_check_cameras_finds_nothing_wrong_in_a_good_list() -> None:
    aimed_phone()
    assert check_cameras(cameras=["phone"], targets=[])["problems"] == []


def test_target_centre_is_the_middle_of_the_bounding_box_in_millimetres() -> None:
    create_box("box", (400, 600, 800), (1000, -500, 0))
    assert target_centre("box")["centre_mm"] == pytest.approx([1000, -500, 400])


def test_target_centre_of_a_missing_object_is_an_error() -> None:
    with pytest.raises(ValueError, match="target object 'nope' does not exist"):
        target_centre("nope")


def parented_phone() -> Any:
    aimed_phone()
    rig = bpy.data.objects.new("rig", None)
    bpy.context.scene.collection.objects.link(rig)
    rig.location = (1.0, 2.0, 0.5)
    rig.rotation_euler = (0.0, 0.0, math.radians(30))
    camera("phone").parent = rig
    bpy.context.view_layer.update()
    return rig


def world_location_mm(name: str) -> tuple[float, ...]:
    return tuple(1000 * value for value in camera(name).matrix_world.translation)


def test_a_parented_camera_is_posed_at_its_world_location() -> None:
    parented_phone()
    info = pose_camera("phone", location_mm=(2000, -2000, 1000))
    assert info["location_mm"] == pytest.approx((2000, -2000, 1000))
    assert world_location_mm("phone") == pytest.approx((2000, -2000, 1000))


def test_a_target_lands_at_its_offset_under_a_turned_parent() -> None:
    parented_phone()
    info = pose_camera("phone", location_mm=(2000, -2000, 1000))
    assert info["frame_offset_pct"] == pytest.approx((20, 10), abs=0.01)
    assert frame_offset_pct("phone", (0, 0, 500)) == pytest.approx((20, 10), abs=0.01)


def test_a_rotation_is_a_world_rotation_under_a_turned_parent() -> None:
    parented_phone()
    pose_camera("phone", rotation_deg=(80, 0, 10))
    euler = camera("phone").matrix_world.to_euler("XYZ")
    assert tuple(math.degrees(angle) for angle in euler) == pytest.approx((80, 0, 10), abs=1e-4)


def test_a_moved_parented_camera_keeps_its_world_rotation() -> None:
    parented_phone()
    pose_camera("phone", rotation_deg=(80, 0, 10))
    before = camera("phone").matrix_world.to_quaternion()
    pose_camera("phone", location_mm=(500, -500, 800))
    after = camera("phone").matrix_world.to_quaternion()
    assert after.rotation_difference(before).angle == pytest.approx(0, abs=1e-6)


def test_restore_puts_a_parented_camera_back_exactly() -> None:
    parented_phone()
    before = camera("phone").matrix_world.copy()
    info = pose_camera("phone", location_mm=(0, 0, 3000), look_at_mm=(1000, 0, 0))
    restore_camera("phone", json.loads(json.dumps(info["previous"])))
    after = camera("phone").matrix_world
    assert [v for row in after for v in row] == pytest.approx(
        [v for row in before for v in row], abs=1e-6
    )
