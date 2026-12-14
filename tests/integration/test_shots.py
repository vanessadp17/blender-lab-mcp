import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from syren.bridge.client import BlenderClient
from syren.config import Settings
from syren.mcp_server import create_server
from tests.mcp_helpers import ZOOM_LENS, call, call_text, write_phone


def test_three_shots_of_one_camera_each_write_their_own_image_and_json(
    blender_client: BlenderClient,
) -> None:
    server = create_server(Settings(), blender_client)
    _, table = call(server, "create_object", name="shot_table", size_mm=[1200, 750, 740])
    _, camera = call(
        server,
        "create_camera",
        name="shot_phone",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [64, 48]},
        location_mm=[0, -4000, 1000],
        aim={"target_name": table["name"]},
    )
    name = camera["name"]
    failed, data = call(
        server,
        "render_shots",
        samples=1,
        shots=[
            {"camera_name": name, "location_mm": [2000, -3000, 1500]},
            {"camera_name": name, "optics": {"focal_length_mm": 15, "resolution_px": [32, 32]}},
            {"camera_name": name, "aim": {"rotation_deg": [80, 0, 10]}},
        ],
    )
    assert not failed, data
    metadata = [json.loads(Path(s["render"]["metadata_path"]).read_text()) for s in data["shots"]]
    images = {Path(shot["render"]["image_path"]) for shot in data["shots"]}
    assert len(images) == 3
    assert all(image.read_bytes().startswith(b"\x89PNG") for image in images)
    assert metadata[0]["camera"]["location_mm"] == pytest.approx([2000, -3000, 1500])
    assert metadata[0]["target"]["name"] == table["name"]
    assert metadata[1]["camera"]["focal_length_mm"] == pytest.approx(15)
    assert metadata[1]["camera"]["resolution_px"] == [32, 32]
    assert metadata[2]["target"] is None

    _, cameras = call(server, "list_cameras")
    restored = next(c for c in cameras["cameras"] if c["name"] == name)
    assert restored["location_mm"] == pytest.approx([0, -4000, 1000])
    assert restored["focal_length_mm"] == pytest.approx(6.9)


def test_an_orbit_around_an_object_renders_from_every_side(blender_client: BlenderClient) -> None:
    server = create_server(Settings(), blender_client)
    _, crate = call(
        server, "create_object", name="orbit_crate", size_mm=[600, 600, 600], location_mm=[0, 0, 0]
    )
    _, camera = call(
        server,
        "create_camera",
        name="orbit_phone",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [32, 24]},
        location_mm=[0, -3000, 1200],
        aim={"target_name": crate["name"]},
    )
    failed, made = call(
        server,
        "orbit_shots",
        camera_name=camera["name"],
        aim={"target_name": crate["name"]},
        distance_mm=2500,
        height_mm=1200,
        count=4,
    )
    assert not failed, made
    failed, data = call(server, "render_shots", samples=1, shots=made["shots"])
    assert not failed, data
    for shot in data["shots"]:
        x, y, z = shot["camera"]["location_mm"]
        assert (x**2 + y**2) ** 0.5 == pytest.approx(2500)
        assert z == pytest.approx(1200)
        assert shot["camera"]["target_fully_in_frame"] is True


def test_a_shot_list_poses_a_parented_camera_at_its_world_place_and_puts_it_back(
    blender_client: BlenderClient,
) -> None:
    server = create_server(Settings(), blender_client)
    _, table = call(server, "create_object", name="rig_table", size_mm=[1200, 750, 740])
    _, camera = call(
        server,
        "create_camera",
        name="rig_phone",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [64, 48]},
        location_mm=[0, -4000, 1000],
        aim={"target_name": table["name"]},
    )
    parent = (
        "import bpy, math\n"
        "rig = bpy.data.objects.new('rig_arm', None)\n"
        "bpy.context.scene.collection.objects.link(rig)\n"
        "rig.location = (1.0, 2.0, 0.5)\n"
        "rig.rotation_euler = (0.0, 0.0, math.radians(30))\n"
        "bpy.data.objects['rig_phone'].parent = rig\n"
        "bpy.context.view_layer.update()\n"
        "result = {}\n"
    )
    failed, data = call(server, "execute_blender_code", code=parent, changes_scene=True)
    assert not failed, data
    _, before = call(server, "list_cameras")
    start = next(c for c in before["cameras"] if c["name"] == camera["name"])
    failed, data = call(
        server,
        "render_shots",
        samples=1,
        shots=[{"camera_name": camera["name"], "location_mm": [2000, -3000, 1500]}],
    )
    assert not failed, data
    posed = json.loads(Path(data["shots"][0]["render"]["metadata_path"]).read_text())
    assert posed["camera"]["location_mm"] == pytest.approx([2000, -3000, 1500])
    _, after = call(server, "list_cameras")
    end = next(c for c in after["cameras"] if c["name"] == camera["name"])
    assert end["location_mm"] == pytest.approx(start["location_mm"], abs=1e-3)
    assert end["rotation_deg"] == pytest.approx(start["rotation_deg"], abs=1e-3)


def test_an_edited_camera_keeps_the_change_and_reports_its_framing(
    blender_client: BlenderClient,
) -> None:
    server = create_server(Settings(), blender_client)
    _, table = call(server, "create_object", name="edit_table", size_mm=[1200, 750, 740])
    _, camera = call(
        server,
        "create_camera",
        name="edit_phone",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [64, 48]},
        location_mm=[0, -4000, 1000],
        aim={"target_name": table["name"]},
    )
    failed, edit = call(
        server,
        "edit_camera",
        name=camera["name"],
        location_mm=[2000, -3000, 1500],
        optics={"focal_length_mm": 12},
        aim={"frame_offset_pct": [20, 10]},
    )
    assert not failed, edit
    assert edit["location_mm"] == pytest.approx([2000, -3000, 1500])
    assert edit["frame_offset_pct"] == pytest.approx([20, 10], abs=0.01)
    assert edit["target_fully_in_frame"] is True
    _, cameras = call(server, "list_cameras")
    kept = next(c for c in cameras["cameras"] if c["name"] == camera["name"])
    assert kept["location_mm"] == pytest.approx([2000, -3000, 1500])
    assert kept["focal_length_mm"] == pytest.approx(12)
    assert kept["target"]["name"] == table["name"]

    failed, cropped = call(
        server, "edit_camera", name=camera["name"], optics={"focal_length_mm": 50}
    )
    assert not failed, cropped
    assert cropped["target_fully_in_frame"] is False


def test_a_camera_keeps_its_lens_name_until_it_has_other_optics(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    write_phone(tmp_path)
    server = create_server(Settings(), blender_client)
    phone = {"profile": "phone_one"}
    _, camera = call(
        server, "create_camera", name="named_phone", optics=phone, aim={"look_at_mm": [0, 900, 0]}
    )
    names: list[str | None] = []
    for optics in (
        {"resolution_px": [1008, 756]},
        {"focal_length_mm": 5.1, "sensor_width_mm": 6.79},
        {"focal_length_mm": 7},
        phone,
    ):
        failed, edited = call(server, "edit_camera", name=camera["name"], optics=optics)
        assert not failed, edited
        _, cameras = call(server, "list_cameras")
        kept = next(c for c in cameras["cameras"] if c["name"] == camera["name"])
        names.append(kept["profile"])
    assert names == ["phone_one", "phone_one", None, "phone_one"]


def test_a_zoom_lens_is_zoomed_by_an_edit_and_by_shots(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    write_phone(tmp_path, {"main": {**ZOOM_LENS, "resolution_px": [60, 40]}})
    server = create_server(Settings(out_dir=tmp_path), blender_client)
    _, box = call(server, "create_object", name="zoom_box", size_mm=[500, 500, 500])
    _, camera = call(
        server,
        "create_camera",
        name="zoom_camera",
        optics={"profile": "phone_one"},
        location_mm=[0, -5000, 250],
        aim={"target_name": box["name"]},
    )
    assert (camera["focal_length_mm"], camera["f_number"]) == pytest.approx((24, 2.8))
    failed, edit = call(server, "edit_camera", name=camera["name"], optics={"focal_length_mm": 70})
    assert not failed, edit
    assert (edit["focal_length_mm"], edit["f_number"]) == pytest.approx((70, 4))
    failed, text = call_text(
        server, "edit_camera", name=camera["name"], optics={"focal_length_mm": 100}
    )
    assert failed
    assert "zooms from 24 to 70 mm" in text
    failed, shots = call(
        server,
        "render_shots",
        shots=[
            {"camera_name": camera["name"], "optics": {"focal_length_mm": 50}, "f_number": 5.6},
            {"camera_name": camera["name"], "optics": {"focal_length_mm": 24}},
        ],
        samples=1,
    )
    assert not failed, shots
    written = [json.loads(Path(s["render"]["metadata_path"]).read_text()) for s in shots["shots"]]
    seen = [info["camera"] for info in written]
    assert [view["focal_length_mm"] for view in seen] == pytest.approx([50, 24])
    assert [view["f_number"] for view in seen] == pytest.approx([5.6, 5.6])
    assert {(view["profile"], view["lens"]) for view in seen} == {("phone_one", "main")}


def test_a_camera_mounted_on_a_rig_follows_it_and_a_shot_list_puts_the_mount_back(
    blender_client: BlenderClient,
) -> None:
    server = create_server(Settings(), blender_client)
    _, rig = call(server, "create_object", name="mount_rig", size_mm=[100, 100, 100])
    _, table = call(server, "create_object", name="mount_table", size_mm=[1200, 750, 740])
    failed, camera = call(
        server,
        "create_camera",
        name="mount_phone",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [64, 48]},
        location_mm=[0, -4000, 1000],
        aim={"target_name": table["name"]},
        parent_name=rig["name"],
    )
    assert not failed, camera
    assert camera["parent_name"] == rig["name"]
    assert camera["location_mm"] == pytest.approx([0, -4000, 1000], abs=1e-2)
    call(server, "move_object", name=rig["name"], location_mm=[1000, 0, 0])
    _, cameras = call(server, "list_cameras")
    moved = next(c for c in cameras["cameras"] if c["name"] == camera["name"])
    assert moved["location_mm"] == pytest.approx([1000, -4000, 1000], abs=1e-2)
    assert moved["parent_name"] == rig["name"]

    failed, data = call(
        server,
        "render_shots",
        samples=1,
        shots=[{"camera_name": camera["name"], "parent_name": "", "location_mm": [0, -3000, 900]}],
    )
    assert not failed, data
    posed = json.loads(Path(data["shots"][0]["render"]["metadata_path"]).read_text())
    assert posed["camera"]["location_mm"] == pytest.approx([0, -3000, 900], abs=1e-2)
    _, cameras = call(server, "list_cameras")
    back = next(c for c in cameras["cameras"] if c["name"] == camera["name"])
    assert back["parent_name"] == rig["name"]
    assert back["location_mm"] == pytest.approx([1000, -4000, 1000], abs=1e-2)

    failed, edit = call(server, "edit_camera", name=camera["name"], parent_name="")
    assert not failed, edit
    assert edit["parent_name"] is None
    assert edit["location_mm"] == pytest.approx([1000, -4000, 1000], abs=1e-2)


def test_a_phone_held_upright_keeps_its_target_and_is_recorded(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    server = create_server(Settings(out_dir=tmp_path), blender_client)
    failed, wide = call(
        server,
        "create_camera",
        name="upright_phone",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [64, 48]},
        location_mm=[0, -2000, 600],
        aim={"look_at_mm": [0, 0, 300], "frame_offset_pct": [30, 40]},
    )
    assert not failed, wide
    failed, tall = call(server, "edit_camera", name=wide["name"], portrait=True)
    assert not failed, tall
    assert tall["fov_deg"] == pytest.approx(wide["fov_deg"][::-1])
    assert tall["frame_offset_pct"] == pytest.approx([30, 40], abs=0.01)
    shot = {"camera_name": wide["name"], "crop": {"aspect_ratio": [9, 16]}}
    failed, rendered = call(server, "render_shots", shots=[shot], samples=1)
    assert not failed, rendered
    image = Path(rendered["shots"][0]["render"]["metadata_path"])
    meta = json.loads(image.read_text())["camera"]
    assert meta["resolution_px"] == [36, 64]
    assert meta["frame"]["portrait"] is True
    assert meta["frame"]["resolution_px"] == [64, 48]


def test_a_crop_is_kept_by_edits_and_put_back_after_a_shot_list(
    blender_client: BlenderClient,
) -> None:
    server = create_server(Settings(), blender_client)
    _, camera = call(
        server,
        "create_camera",
        name="crop_phone",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [64, 48]},
        location_mm=[0, -4000, 1000],
        aim={"look_at_mm": [0, 0, 500], "frame_offset_pct": [70, 50]},
        crop={"aspect_ratio": [16, 9]},
    )
    name = camera["name"]
    assert camera["resolution_px"] == [64, 36]
    assert camera["frame_offset_pct"] == pytest.approx([70, 50], abs=0.01)

    failed, edited = call(server, "edit_camera", name=name, optics={"resolution_px": [128, 96]})
    assert not failed, edited
    assert edited["resolution_px"] == [128, 72]

    failed, data = call(
        server,
        "render_shots",
        samples=1,
        shots=[
            {"camera_name": name, "crop": {"aspect_ratio": 1}},
            {"camera_name": name, "crop": {"size_px": [40, 60]}},
            {"camera_name": name, "crop": "none"},
        ],
    )
    assert not failed, data
    renders = [json.loads(Path(s["render"]["metadata_path"]).read_text()) for s in data["shots"]]
    assert [r["camera"]["resolution_px"] for r in renders] == [[96, 96], [40, 60], [128, 96]]
    assert all(r["camera"]["frame"]["resolution_px"] == [128, 96] for r in renders)
    assert all(
        shot["camera"]["frame_offset_pct"] == pytest.approx([70, 50], abs=0.01)
        for shot in data["shots"]
    )

    _, cameras = call(server, "list_cameras")
    restored = next(c for c in cameras["cameras"] if c["name"] == name)
    assert restored["resolution_px"] == [128, 72]
    assert restored["frame"]["crop"] == {"aspect_ratio": [16, 9]}


def test_a_mode_with_part_of_the_sensor_is_enlarged_to_the_size_of_the_photo(
    blender_client: BlenderClient, tmp_path: Path, builtin_dir: Path
) -> None:
    lens: dict[str, object] = {
        "focal_length_mm": 6.9,
        "sensor_width_mm": 9.6,
        "resolution_px": [64, 48],
        "f_number": 1.7,
        "source": "https://example.test/exif",
        "modes": {"2x": {"sensor_width_mm": 4.8, "source": "https://example.test/2x"}},
    }
    write_phone(tmp_path, {"main": lens})
    assert builtin_dir.is_dir()
    server = create_server(Settings(out_dir=tmp_path / "out"), blender_client)
    # far from what the other tests left in the scene
    place = {"location_mm": [90000, 0, 0], "label": "box"}
    failed, box = call(server, "create_object", name="zoomed", size_mm=[600] * 3, **place)
    assert not failed, box
    optics = {"profile": "phone_one", "mode": "2x"}
    failed, camera = call(
        server,
        "create_camera",
        name="zoom_phone",
        optics=optics,
        location_mm=[90000, -4000, 300],
        aim={"target_name": box["name"]},
        crop={"aspect_ratio": [16, 9]},
    )
    assert not failed, camera
    assert camera["resolution_px"] == [64, 36]
    extra = {"format": "jpeg", "samples": 1, "depth": True, "boxes": True}
    failed, render = call(server, "render_camera", camera_name=camera["name"], **extra)
    assert not failed, render
    assert render["resolution_px"] == [64, 36]
    for key in ("image_path", "mask_path", "object_mask_path", "depth_path"):
        with Image.open(render[key]) as image:
            assert image.size == (64, 36)
    assert Path(render["image_path"]).suffix == ".jpg"
    meta = json.loads(Path(render["metadata_path"]).read_text())
    assert meta["camera"]["rendered_px"] == [32, 18]
    assert meta["camera"]["frame"]["detail_width_px"] == 32
    (entry,) = (o for o in meta["objects"] if o["name"] == box["name"])
    assert entry["box_px"] == pytest.approx(entry["full_box_px"], abs=2)

    whole = {"camera_name": camera["name"], "optics": {"profile": "phone_one"}}
    failed, shots = call(server, "render_shots", shots=[whole], samples=1)
    assert not failed, shots
    meta = json.loads(Path(shots["shots"][0]["render"]["metadata_path"]).read_text())
    assert meta["camera"]["rendered_px"] == meta["camera"]["resolution_px"] == [64, 36]


def test_a_video_mode_has_the_view_that_measuring_it_against_a_photo_gives(
    blender_client: BlenderClient, tmp_path: Path, builtin_dir: Path
) -> None:
    lens: dict[str, object] = {
        "focal_length_mm": 6.9,
        "sensor_width_mm": 9.6,
        "resolution_px": [160, 120],
        "f_number": 1.7,
        "source": "https://example.test/exif",
    }
    write_phone(tmp_path, {"main": lens})
    assert builtin_dir.is_dir()
    server = create_server(Settings(out_dir=tmp_path / "out"), blender_client)
    failed, copied = call(server, "copy_profile", profile="phone_one", new_profile="my_phone")
    assert not failed, copied
    failed, saved = call(
        server,
        "save_mode",
        profile="my_phone",
        lens="main",
        mode="video_4k30",
        resolution_px=[192, 108],
        sensor_width_mm=7.68,
        source="measured on my phone",
    )
    assert not failed, saved
    # far from what the other tests left in the scene
    place = {"location_mm": [-90000, 0, 0], "label": "sheet"}
    failed, sheet = call(server, "create_object", name="sheet", size_mm=[1500, 20, 900], **place)
    assert not failed, sheet
    failed, camera = call(
        server,
        "create_camera",
        name="video_phone",
        optics={"profile": "my_phone"},
        location_mm=[-90000, -2500, 450],
        aim={"target_name": sheet["name"]},
    )
    assert not failed, camera
    video = {"profile": "my_phone", "mode": "video_4k30"}
    shots = [{"camera_name": camera["name"]}, {"camera_name": camera["name"], "optics": video}]
    failed, data = call(server, "render_shots", shots=shots, samples=1, boxes=True)
    assert not failed, data
    renders = [shot["render"] for shot in data["shots"]]
    photo, frame = (json.loads(Path(r["metadata_path"]).read_text()) for r in renders)
    assert photo["camera"]["resolution_px"] == [160, 120]
    assert frame["camera"]["mode"] == "video_4k30"
    assert frame["camera"]["resolution_px"] == [192, 108]
    # 160 pixels on 9.6 mm leave 128 on the 7.68 mm that the video uses
    assert frame["camera"]["rendered_px"] == [128, 72]
    with Image.open(renders[1]["image_path"]) as image:
        assert image.size == (192, 108)

    def share(meta: dict[str, Any]) -> float:
        (entry,) = (o for o in meta["objects"] if o["name"] == sheet["name"])
        assert entry["box_px"] == pytest.approx(entry["full_box_px"], abs=2)
        left, _, right, _ = entry["full_box_px"]
        return (right - left) / meta["camera"]["resolution_px"][0]

    assert 9.6 * share(photo) / share(frame) == pytest.approx(7.68, rel=0.002)
