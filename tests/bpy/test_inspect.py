import math

import bpy
import pytest

from syren.blender_side.camera import create_camera
from syren.blender_side.inspect import get_object, list_cameras, list_objects
from syren.blender_side.objects import create_box, create_cylinder

TABLE_MM = (1500, 800, 750)
PHONE = {"focal_length_mm": 5.96, "sensor_width_mm": 7.935, "resolution_px": (5712, 4284)}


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


def test_a_scene_without_cameras_lists_none() -> None:
    create_box("table", TABLE_MM, (0, 0, 0))
    assert list_cameras() == {"cameras": []}


def test_a_created_camera_lists_its_optics_pose_and_aim() -> None:
    create_box("table", TABLE_MM, (0, 0, 0))
    created = create_camera(
        "phone",
        location_mm=(2400, -2600, 1600),
        target_name="table",
        frame_offset_pct=(10, -5),
        f_number=1.6,
        profile="iphone_17",
        lens="main",
        mode="48mp",
        zoom=7,
        digital_zoom=1.4,
        **PHONE,
    )
    [camera] = list_cameras()["cameras"]
    assert camera["name"] == "phone"
    assert camera["location_mm"] == pytest.approx(created["location_mm"])
    assert camera["focal_length_mm"] == pytest.approx(5.96)
    assert camera["sensor_width_mm"] == pytest.approx(7.935)
    assert camera["sensor_height_mm"] == pytest.approx(created["sensor_height_mm"])
    assert camera["resolution_px"] == [5712, 4284]
    assert camera["fov_deg"] == pytest.approx(created["fov_deg"])
    assert camera["profile"] == "iphone_17"
    assert camera["lens"] == "main"
    assert camera["mode"] == "48mp"
    assert (camera["zoom"], camera["digital_zoom"]) == (7, 1.4)
    assert camera["f_number"] == pytest.approx(1.6)
    assert camera["focus_distance_mm"] == pytest.approx(created["focus_distance_mm"])
    assert camera["target"]["name"] == "table"
    assert camera["target"]["point_mm"] == pytest.approx(created["target_mm"])
    assert camera["target"]["frame_offset_pct"] == pytest.approx((10, -5))
    assert camera["is_scene_camera"] is True


def test_a_camera_rotation_is_its_world_rotation_in_degrees() -> None:
    create_camera("phone", location_mm=(0, 0, 1500), look_at_mm=(0, 1000, 1500), **PHONE)
    [camera] = list_cameras()["cameras"]
    assert camera["rotation_deg"] == pytest.approx((90, 0, 0), abs=1e-4)


def test_a_bare_camera_lists_blender_optics_and_no_aim() -> None:
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 1920, 1080
    data = bpy.data.cameras.new("bare")
    data.lens, data.sensor_width = 35, 36
    obj = bpy.data.objects.new("bare", data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (1, 2, 3)
    bpy.context.view_layer.update()
    [camera] = list_cameras()["cameras"]
    assert camera["location_mm"] == pytest.approx((1000, 2000, 3000))
    assert camera["focal_length_mm"] == pytest.approx(35)
    assert camera["resolution_px"] == [1920, 1080]
    assert camera["profile"] is None
    assert camera["lens"] is None
    assert camera["mode"] is None
    assert (camera["zoom"], camera["digital_zoom"]) == (None, None)
    assert camera["f_number"] is None
    assert camera["focus_distance_mm"] is None
    assert camera["target"] is None
    assert camera["is_scene_camera"] is False


def test_only_the_scene_camera_is_flagged_and_cameras_are_sorted() -> None:
    create_camera("b", location_mm=(0, 0, 0), **PHONE)
    create_camera("a", location_mm=(0, 0, 0), **PHONE)
    cameras = list_cameras()["cameras"]
    assert [c["name"] for c in cameras] == ["a", "b"]
    assert [c["is_scene_camera"] for c in cameras] == [True, False]


def test_camera_positions_read_millimetres_at_millimetre_scene_units() -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    create_camera("phone", location_mm=(500, 0, 1500), **PHONE)
    [camera] = list_cameras()["cameras"]
    assert camera["location_mm"] == pytest.approx((500, 0, 1500))
