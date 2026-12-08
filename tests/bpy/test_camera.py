import math

import bpy
import pytest
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from blender_lab.blender_side.camera import create_camera
from blender_lab.blender_side.objects import create_box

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


def frame_offset_pct(name: str, point_mm: tuple[float, float, float]) -> tuple[float, float]:
    x, y, _ = world_to_camera_view(
        bpy.context.scene, bpy.data.objects[name], Vector([v / 1000 for v in point_mm])
    )
    return (x - 0.5) * 200, (y - 0.5) * 200


@pytest.mark.parametrize("offset", [(0, 0), (70, 50), (-80, 80), (-30, -90)])
def test_a_look_at_point_lands_at_the_requested_frame_offset(offset: tuple[float, float]) -> None:
    target = (1000, 2000, 500)
    info = create_camera(
        "phone", location_mm=(0, 0, 1500), look_at_mm=target, frame_offset_pct=offset, **PHONE
    )
    assert frame_offset_pct(info["name"], target) == pytest.approx(offset, abs=1e-3)
    assert info["frame_offset_pct"] == pytest.approx(offset, abs=1e-3)
    assert info["target_mm"] == pytest.approx(target)


def test_an_aimed_camera_has_no_roll() -> None:
    info = create_camera(
        "phone",
        location_mm=(0, 0, 1500),
        look_at_mm=(1000, 2000, 500),
        frame_offset_pct=(70, 50),
        **PHONE,
    )
    matrix = bpy.data.objects[info["name"]].matrix_world
    assert matrix.col[0].z == pytest.approx(0, abs=1e-6)
    assert matrix.col[1].z > 0


def test_a_target_object_is_aimed_at_by_its_bounding_box_centre() -> None:
    table = create_box("table", (1200, 750, 740), (2000, 0, 0))
    info = create_camera("phone", location_mm=(0, -3000, 1000), target_name=table["name"], **PHONE)
    assert info["target_mm"] == pytest.approx((2000, 0, 370))
    assert frame_offset_pct(info["name"], (2000, 0, 370)) == pytest.approx((0, 0), abs=1e-3)


def test_a_wide_lens_keeps_an_offset_target_fully_in_frame() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    info = create_camera(
        "phone",
        location_mm=(0, -4000, 1000),
        target_name="table",
        frame_offset_pct=(50, 40),
        **PHONE,
    )
    assert info["target_fully_in_frame"] is True
    assert info["frame_offset_pct"] == pytest.approx((50, 40), abs=1e-3)
    low, high = info["target_bounds_pct"]
    assert all(-100 <= v <= 100 for v in (*low, *high))


def test_a_telephoto_lens_reports_the_target_cropped() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    tele = {**PHONE, "focal_length_mm": 50}
    info = create_camera(
        "tele", location_mm=(0, -4000, 1000), target_name="table", frame_offset_pct=(70, 50), **tele
    )
    assert info["target_fully_in_frame"] is False


def test_a_missing_target_is_an_error_and_leaves_no_camera_behind() -> None:
    with pytest.raises(ValueError, match="ghost"):
        create_camera("phone", location_mm=(0, 0, 0), target_name="ghost", **PHONE)
    assert "phone" not in bpy.data.objects
    assert "phone" not in bpy.data.cameras


def test_a_target_object_and_a_look_at_point_together_are_an_error() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    with pytest.raises(ValueError, match="one"):
        create_camera("phone", (0, -4000, 1000), target_name="table", look_at_mm=(0, 0, 0), **PHONE)
    assert "phone" not in bpy.data.objects


def test_a_target_straight_overhead_cannot_sit_off_centre_without_roll() -> None:
    with pytest.raises(ValueError, match="level"):
        create_camera(
            "phone",
            location_mm=(0, 0, 0),
            look_at_mm=(0, 0, 1000),
            frame_offset_pct=(50, 0),
            **PHONE,
        )
    assert "phone" not in bpy.data.objects


def test_the_aim_is_stored_on_the_camera_for_later_renders() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    info = create_camera(
        "phone",
        location_mm=(0, -4000, 1000),
        target_name="table",
        frame_offset_pct=(50, 40),
        **PHONE,
    )
    obj = bpy.data.objects[info["name"]]
    assert obj["target_name"] == "table"
    assert list(obj["target_mm"]) == pytest.approx([0, 0, 370], abs=1e-3)
    assert list(obj["frame_offset_pct"]) == pytest.approx([50, 40], abs=1e-3)


def test_a_look_at_point_is_stored_without_a_target_name() -> None:
    info = create_camera(
        "phone",
        location_mm=(0, 0, 1500),
        look_at_mm=(1000, 2000, 500),
        frame_offset_pct=(10, 20),
        **PHONE,
    )
    obj = bpy.data.objects[info["name"]]
    assert "target_name" not in obj
    assert list(obj["target_mm"]) == pytest.approx([1000, 2000, 500])


def test_an_unaimed_camera_stores_no_aim() -> None:
    obj = bpy.data.objects[create_camera("phone", (0, 0, 1500), **PHONE)["name"]]
    assert not {"target_name", "target_mm", "frame_offset_pct"} & set(obj.keys())


def test_the_resolution_is_stored_on_the_camera_for_later_renders() -> None:
    first = bpy.data.objects[create_camera("a", (0, 0, 1500), **PHONE)["name"]]
    create_camera("b", (0, 0, 1500), **{**PHONE, "resolution_px": (640, 480)})
    assert list(first["resolution_px"]) == [4000, 3000]


def test_an_f_number_turns_on_depth_of_field_focused_on_the_target() -> None:
    target = (0, 0, 500)
    info = create_camera(
        "phone", location_mm=(0, -3000, 500), look_at_mm=target, f_number=1.6, **PHONE
    )
    dof = bpy.data.objects[info["name"]].data.dof
    assert dof.use_dof is True
    assert dof.aperture_fstop == pytest.approx(1.6)
    assert dof.focus_distance == pytest.approx(3.0)
    assert info["f_number"] == pytest.approx(1.6)
    assert info["focus_distance_mm"] == pytest.approx(3000)


def test_an_unaimed_camera_focuses_where_it_is_told() -> None:
    info = create_camera("phone", location_mm=(0, 0, 1500), f_number=2.4, focus_mm=2000, **PHONE)
    assert bpy.data.objects[info["name"]].data.dof.focus_distance == pytest.approx(2.0)
    assert info["focus_distance_mm"] == pytest.approx(2000)


def test_an_explicit_focus_distance_beats_the_target_distance() -> None:
    info = create_camera(
        "phone",
        location_mm=(0, -3000, 500),
        look_at_mm=(0, 0, 500),
        f_number=1.6,
        focus_mm=1000,
        **PHONE,
    )
    assert info["focus_distance_mm"] == pytest.approx(1000)


def test_without_an_f_number_there_is_no_depth_of_field() -> None:
    info = create_camera("phone", location_mm=(0, 0, 1500), **PHONE)
    assert bpy.data.objects[info["name"]].data.dof.use_dof is False
    assert info["f_number"] is None
    assert info["focus_distance_mm"] is None


def test_an_f_number_with_nothing_to_focus_on_is_an_error() -> None:
    with pytest.raises(ValueError, match="focus"):
        create_camera("phone", location_mm=(0, 0, 1500), f_number=1.6, **PHONE)
    assert "phone" not in bpy.data.objects


def test_focus_reads_back_in_millimetres_with_millimetre_scene_units() -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    info = create_camera(
        "phone", location_mm=(0, -3000, 500), look_at_mm=(0, 0, 500), f_number=1.6, **PHONE
    )
    assert info["focus_distance_mm"] == pytest.approx(3000)


def test_the_profile_and_lens_are_stored_on_the_camera() -> None:
    info = create_camera(
        "phone",
        location_mm=(0, 0, 1500),
        profile="iphone_13",
        lens="main",
        **PHONE,
    )
    obj = bpy.data.objects[info["name"]]
    assert (obj["profile"], obj["lens"]) == ("iphone_13", "main")


def test_a_target_with_corners_behind_the_camera_has_no_bounds_and_is_not_in_frame() -> None:
    create_box("room", size_mm=(4000, 4000, 4000), location_mm=(0, 0, 0))
    info = create_camera("inside", location_mm=(1500, 0, 1000), target_name="room", **PHONE)
    assert info["target_bounds_pct"] is None
    assert info["target_fully_in_frame"] is False
