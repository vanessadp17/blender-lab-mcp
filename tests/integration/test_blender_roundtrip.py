import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from syren.bridge.client import BlenderClient, BlenderError
from syren.bridge.snippets import build_call
from syren.config import Settings
from syren.mcp_server import create_server
from tests.mcp_helpers import PHONE_LENS, WITH_MODES, call, write_phone
from tests.model_files import BOX_MM, write_box_glb, write_box_gltf, write_box_obj


def test_probe_runs_in_real_blender(blender_client: BlenderClient) -> None:
    outcome = blender_client.execute(build_call("syren.blender_side.probe", "probe"))
    assert outcome.result["blender_version"].startswith("5.3")


def test_blender_errors_surface_with_a_traceback(blender_client: BlenderClient) -> None:
    with pytest.raises(BlenderError, match="ZeroDivisionError"):
        blender_client.execute("1 / 0")


def test_mcp_status_tool_reports_connected(blender_client: BlenderClient) -> None:
    server = create_server(client=blender_client)
    failed, data = call(server, "blender_status")
    assert not failed
    assert data["connected"] is True


def test_create_object_builds_a_true_size_table(blender_client: BlenderClient) -> None:
    server = create_server(client=blender_client)
    failed, data = call(
        server, "create_object", name="table", size_mm=[1200, 750, 740], location_mm=[0, 0, 0]
    )
    assert not failed
    code = f"import bpy\nresult = {{'dims': list(bpy.data.objects[{data['name']!r}].dimensions)}}"
    probe = blender_client.execute(code)
    assert probe.result["dims"] == pytest.approx([1.2, 0.75, 0.74])


def test_create_object_builds_a_true_size_cylinder(blender_client: BlenderClient) -> None:
    server = create_server(client=blender_client)
    failed, data = call(
        server, "create_object", name="pipe", shape="cylinder", diameter_mm=80, height_mm=300
    )
    assert not failed
    code = f"import bpy\nresult = {{'dims': list(bpy.data.objects[{data['name']!r}].dimensions)}}"
    probe = blender_client.execute(code)
    assert probe.result["dims"] == pytest.approx([0.08, 0.08, 0.3])


def test_create_object_builds_a_true_size_sphere_and_plane(blender_client: BlenderClient) -> None:
    server = create_server(client=blender_client)
    failed, ball = call(server, "create_object", name="ball", shape="sphere", diameter_mm=220)
    assert not failed
    failed, floor = call(server, "create_object", name="floor", shape="plane", size_mm=[4000, 3000])
    assert not failed
    code = (
        "import bpy\n"
        f"result = {{'ball': list(bpy.data.objects[{ball['name']!r}].dimensions),"
        f" 'floor': list(bpy.data.objects[{floor['name']!r}].dimensions)}}"
    )
    probe = blender_client.execute(code).result
    assert probe["ball"] == pytest.approx([0.22, 0.22, 0.22])
    assert probe["floor"] == pytest.approx([4.0, 3.0, 0.0], abs=1e-6)


def test_create_object_parents_a_leg_to_a_table_top(blender_client: BlenderClient) -> None:
    server = create_server(client=blender_client)
    _, top = call(server, "create_object", name="top", size_mm=[1200, 750, 40])
    failed, leg = call(
        server,
        "create_object",
        name="leg",
        shape="cylinder",
        diameter_mm=50,
        height_mm=700,
        location_mm=[500, 300, 0],
        parent_name=top["name"],
    )
    assert not failed
    code = f"import bpy\nresult = {{'parent': bpy.data.objects[{leg['name']!r}].parent.name}}"
    assert blender_client.execute(code).result["parent"] == top["name"]


def test_create_object_labels_the_group_and_its_parts(blender_client: BlenderClient) -> None:
    server = create_server(client=blender_client)
    _, top = call(server, "create_object", name="top", size_mm=[1200, 750, 40], label="table")
    _, leg = call(
        server,
        "create_object",
        name="leg",
        size_mm=[50, 50, 700],
        parent_name=top["name"],
        label="table_leg",
    )
    code = (
        "import bpy\nresult = {'labels': ["
        f"bpy.data.objects[{top['name']!r}]['label'], bpy.data.objects[{leg['name']!r}]['label']]}}"
    )
    assert blender_client.execute(code).result["labels"] == ["table", "table_leg"]


def test_create_camera_aims_at_a_table_off_centre(blender_client: BlenderClient) -> None:
    server = create_server(client=blender_client)
    _, table = call(server, "create_object", name="table", size_mm=[1200, 750, 740])
    failed, cam = call(
        server,
        "create_camera",
        name="phone",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [4000, 3000]},
        location_mm=[0, -4000, 1000],
        aim={"target_name": table["name"], "frame_offset_pct": [50, 40]},
    )
    assert not failed
    assert cam["frame_offset_pct"] == pytest.approx([50, 40], abs=0.01)
    assert cam["target_fully_in_frame"] is True
    code = (
        "import bpy\n"
        "from bpy_extras.object_utils import world_to_camera_view\n"
        "from mathutils import Vector\n"
        f"cam = bpy.data.objects[{cam['name']!r}]\n"
        f"table = bpy.data.objects[{table['name']!r}]\n"
        "centre = table.matrix_world @ (sum((Vector(c) for c in table.bound_box), Vector()) / 8)\n"
        "x, y, _ = world_to_camera_view(bpy.context.scene, cam, centre)\n"
        "result = {'x': (x - 0.5) * 200, 'y': (y - 0.5) * 200}\n"
    )
    seen = blender_client.execute(code).result
    assert [seen["x"], seen["y"]] == pytest.approx([50, 40], abs=0.01)


def test_render_camera_writes_a_png_and_a_jpeg_with_metadata(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    server = create_server(Settings(), blender_client)
    _, table = call(server, "create_object", name="table", size_mm=[1200, 750, 740])
    call(
        server,
        "create_camera",
        name="phone",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [64, 48]},
        location_mm=[0, -4000, 1000],
        aim={"target_name": table["name"], "frame_offset_pct": [50, 40]},
    )
    failed, png = call(server, "render_camera", samples=4)
    assert not failed
    failed, jpeg = call(server, "render_camera", format="jpeg", quality=90, samples=4)
    assert not failed
    assert Path(png["image_path"]).read_bytes().startswith(b"\x89PNG")
    assert Path(jpeg["image_path"]).read_bytes().startswith(b"\xff\xd8")
    assert (png["number"], jpeg["number"]) == (1, 2)
    meta = json.loads(Path(png["metadata_path"]).read_text())
    assert meta["camera"]["resolution_px"] == [64, 48]
    assert meta["target"]["name"] == table["name"]


def test_render_through_a_device_profile_records_it(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    write_phone(tmp_path)
    server = create_server(Settings(), blender_client)
    _, table = call(server, "create_object", name="table", size_mm=[1200, 750, 740])
    failed, cam = call(
        server,
        "create_camera",
        name="phone",
        optics={"profile": "phone_one", "resolution_px": [64, 48]},
        location_mm=[0, -2500, 800],
        aim={"target_name": table["name"]},
    )
    assert not failed
    assert cam["focal_length_mm"] == pytest.approx(5.1)
    assert cam["f_number"] == pytest.approx(1.6)
    assert cam["focus_distance_mm"] == pytest.approx(2500, rel=0.1)
    failed, render = call(server, "render_camera", samples=4)
    assert not failed
    meta = json.loads(Path(render["metadata_path"]).read_text())
    assert (meta["camera"]["profile"], meta["camera"]["lens"]) == ("phone_one", "main")
    assert meta["camera"]["f_number"] == pytest.approx(1.6)


def test_a_mode_is_found_in_the_list_and_the_render_json_and_goes_with_the_lens(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    write_phone(tmp_path, {**WITH_MODES, "tele": PHONE_LENS})
    server = create_server(Settings(), blender_client)

    def listed() -> tuple[str, str | None]:
        cameras = call(server, "list_cameras")[1]["cameras"]
        [mine] = [camera for camera in cameras if camera["name"] == cam["name"]]
        return mine["lens"], mine["mode"]

    optics = {"profile": "phone_one", "mode": "2x", "resolution_px": [64, 48]}
    failed, cam = call(
        server,
        "create_camera",
        name="phone",
        optics=optics,
        location_mm=[0, -2500, 800],
        aim={"look_at_mm": [0, 0, 400]},
    )
    assert not failed, cam
    assert cam["sensor_width_mm"] == pytest.approx(3.395)
    assert listed() == ("main", "2x")
    failed, render = call(server, "render_camera", samples=4)
    assert not failed, render
    meta = json.loads(Path(render["metadata_path"]).read_text())
    assert (meta["camera"]["lens"], meta["camera"]["mode"]) == ("main", "2x")
    failed, edited = call(
        server, "edit_camera", name=cam["name"], optics={"profile": "phone_one", "lens": "tele"}
    )
    assert not failed, edited
    assert listed() == ("tele", None)


def test_get_object_reads_back_what_create_object_built(blender_client: BlenderClient) -> None:
    server = create_server(client=blender_client)
    failed, created = call(
        server, "create_object", name="desk", size_mm=[1500, 800, 750], location_mm=[200, -100, 0]
    )
    assert not failed
    failed, read = call(server, "get_object", name=created["name"])
    assert not failed
    assert read["dimensions_mm"] == pytest.approx(created["dimensions_mm"])
    assert read["location_mm"] == pytest.approx(created["location_mm"])
    assert read["rotation_deg"] == pytest.approx([0, 0, 0])


def test_a_moved_and_turned_object_reads_back_through_blender(
    blender_client: BlenderClient,
) -> None:
    server = create_server(client=blender_client)
    _, top = call(server, "create_object", name="bench", size_mm=[1500, 800, 30])
    _, leg = call(
        server,
        "create_object",
        name="bench_leg",
        size_mm=[50, 50, 720],
        location_mm=[500, 0, 0],
        parent_name=top["name"],
    )
    failed, moved = call(server, "move_object", name=top["name"], location_mm=[1000, 0, 720])
    assert not failed
    failed, _ = call(server, "rotate_object", name=top["name"], rotation_deg=[0, 0, 90])
    assert not failed
    _, read = call(server, "get_object", name=top["name"])
    assert read["location_mm"] == pytest.approx(moved["location_mm"])
    assert read["rotation_deg"] == pytest.approx([0, 0, 90])
    _, child = call(server, "get_object", name=leg["name"])
    assert child["location_mm"] == pytest.approx([1000, 500, 720], abs=1e-3)


def test_masks_match_the_labels_of_a_box_and_a_cylinder(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    blender_client.execute(
        "import bpy\n"
        "bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)\n"
        "result = {}"
    )
    server = create_server(Settings(out_dir=tmp_path / "out"), blender_client)
    call(server, "create_object", name="crate", size_mm=[600, 600, 600], label="box")
    call(
        server,
        "create_object",
        name="pipe",
        shape="cylinder",
        diameter_mm=300,
        height_mm=600,
        location_mm=[1000, 0, 0],
        label="cylinder",
    )
    call(
        server,
        "create_camera",
        name="cam",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [80, 60]},
        location_mm=[500, -3000, 300],
        aim={"look_at_mm": [500, 0, 300]},
        f_number=1.8,
    )
    failed, data = call(server, "render_camera", samples=1)
    assert not failed
    meta = json.loads(Path(data["metadata_path"]).read_text())
    assert meta["labels"] == {"box": 1, "cylinder": 2}
    assert {o["name"]: o["id"] for o in meta["objects"]} == {"crate": 1, "pipe": 2}
    # 1 m apart, seen from 3 m: the objects are centred 9.6 px either side of the middle
    for path in (data["mask_path"], data["object_mask_path"]):
        with Image.open(path) as image:
            assert image.size == (80, 60)
            row = [image.getpixel((x, 30)) for x in (2, 30, 50, 77)]
        assert row == [0, 1, 2, 0]
    failed, bare = call(server, "render_camera", samples=1, masks=False, boxes=True)
    assert not failed
    assert (bare["mask_path"], bare["object_mask_path"]) == (None, None)
    files = Path(bare["metadata_path"]).parent.glob("0002*")
    assert sorted(p.name for p in files) == ["0002.json", "0002.png"]
    assert all(o["box_px"] for o in json.loads(Path(bare["metadata_path"]).read_text())["objects"])


def test_depth_normals_and_boxes_match_a_crate_of_known_size(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    blender_client.execute(
        "import bpy\n"
        "bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)\n"
        "result = {}"
    )
    server = create_server(Settings(out_dir=tmp_path / "out"), blender_client)
    call(server, "create_object", name="crate", size_mm=[1000, 1000, 1000], label="box")
    call(
        server,
        "create_camera",
        name="cam",
        optics={"focal_length_mm": 6, "sensor_width_mm": 9, "resolution_px": [90, 60]},
        location_mm=[0, -2500, 500],
        aim={"look_at_mm": [0, 0, 500]},
    )
    failed, data = call(
        server, "render_camera", samples=1, dataset="crates", depth=True, normals=True, boxes=True
    )
    assert not failed
    target = Path(data["dataset_path"])
    row = json.loads((target / "metadata.jsonl").read_text())
    # the front face is 1 m wide at 2 m, so 30 px at a focal length of 60 px
    (crate,) = row["objects"]
    assert crate["box_px"] == [30, 15, 60, 45]
    assert crate["full_box_px"] == pytest.approx([30, 15, 60, 45], abs=0.02)
    with Image.open(target / row["depth_file_name"]) as image:
        depths = [image.getpixel(point) for point in ((45, 30), (31, 16), (5, 5))]
    assert [value * row["depth_unit_mm"] for value in depths] == [2000, 2000, 0]
    with Image.open(target / row["normals_file_name"]) as image:
        assert image.getpixel((45, 30)) == pytest.approx((127.5, 127.5, 255), abs=1)


def test_a_yolo_dataset_is_made_from_real_renders(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    blender_client.execute(
        "import bpy\n"
        "bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)\n"
        "result = {}"
    )
    server = create_server(Settings(out_dir=tmp_path / "out"), blender_client)
    call(server, "create_object", name="crate", size_mm=[1000, 1000, 1000], label="box")
    call(
        server,
        "create_camera",
        name="cam",
        optics={"focal_length_mm": 6, "sensor_width_mm": 9, "resolution_px": [90, 60]},
        location_mm=[0, -2500, 500],
        aim={"look_at_mm": [0, 0, 500]},
    )
    render = {"samples": 1, "dataset": "crates"}
    failed, data = call(server, "render_camera", **render, layout="yolo_detect")
    assert not failed
    for _ in range(2):
        failed, data = call(server, "render_camera", **render)
        assert not failed
    assert (data["split"], data["labels"]) == ("val", ["box"])
    target = Path(data["dataset_path"])
    splits = enumerate(("train", "train", "val"), 1)
    stems = [f"{split}/untitled_crates_img_{number}" for number, split in splits]
    assert sorted(p.relative_to(target).as_posix() for p in target.rglob("*.*")) == [
        "data.yaml",
        *(f"images/{stem}.jpg" for stem in stems),
        *(f"labels/{stem}.txt" for stem in stems),
    ]
    # the front face fills 30 of 90 and 30 of 60 px, in the middle
    text = (target / "labels" / f"{stems[0]}.txt").read_text()
    assert text == "0 0.5 0.5 0.333333 0.5\n"
    assert sorted(p.name for p in target.parent.iterdir()) == ["crates", "crates.state.json"]
    assert [p.name for p in target.parent.parent.iterdir()] == ["untitled"]


def test_set_material_colours_an_object_through_blender(blender_client: BlenderClient) -> None:
    server = create_server(client=blender_client)
    _, crate = call(server, "create_object", name="crate", size_mm=[600, 600, 600])
    failed, painted = call(server, "set_material", name=crate["name"], base_color="#C0392B")
    assert not failed
    assert painted["base_color"] == "#C0392B"
    code = (
        "import bpy\n"
        f"material = bpy.data.objects[{crate['name']!r}].active_material\n"
        "result = {'colour': list(material.node_tree.nodes['Principled BSDF']"
        ".inputs['Base Color'].default_value)}"
    )
    colour = blender_client.execute(code).result["colour"]
    assert colour[:3] == pytest.approx(painted["base_color_linear"])


def centre_pixel(image_path: str) -> tuple[int, ...]:
    with Image.open(image_path) as image:
        pixel = image.convert("RGB").getpixel((image.width // 2, image.height // 2))
    assert isinstance(pixel, tuple)
    return pixel


def test_a_render_is_lit_and_coloured_with_tools_only(blender_client: BlenderClient) -> None:
    blender_client.execute(
        "import bpy\n"
        "bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)\n"
        "result = {}"
    )
    out_dir = Path(__file__).resolve().parents[2] / "out" / "tests" / "look"
    server = create_server(Settings(out_dir=out_dir), blender_client)
    _, crate = call(server, "create_object", name="crate", size_mm=[600, 600, 600])
    call(server, "set_material", name=crate["name"], base_color="#C0392B")
    failed, sun = call(
        server,
        "add_light",
        name="sun",
        kind="sun",
        location_mm=[-2000, -3000, 4000],
        irradiance_w_m2=3,
        target_name=crate["name"],
    )
    assert not failed
    call(
        server,
        "create_camera",
        name="phone",
        optics={"focal_length_mm": 50, "sensor_width_mm": 36, "resolution_px": [32, 24]},
        location_mm=[0, -4000, 1500],
        aim={"target_name": crate["name"]},
    )
    _, lit = call(server, "render_camera", samples=8)
    call(server, "delete_object", name=sun["name"])
    _, dark = call(server, "render_camera", samples=8)
    red, green, blue = centre_pixel(lit["image_path"])
    assert Path(lit["image_path"]).is_relative_to(out_dir)
    assert red > 60
    assert red > 2 * max(green, blue)
    assert centre_pixel(dark["image_path"])[0] < red / 4


@pytest.mark.parametrize("scene_scale", [1.0, 0.001])
def test_imported_models_match_a_known_size_in_every_unit(
    blender_client: BlenderClient, tmp_path: Path, scene_scale: float
) -> None:
    blender_client.execute(
        "import bpy\n"
        "bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)\n"
        f"bpy.context.scene.unit_settings.scale_length = {scene_scale}\n"
        "result = {}"
    )
    models = tmp_path / "assets" / "models"
    files = [(write_box_obj(models, unit).name, unit) for unit in ("mm", "cm", "m")]
    files += [(write_box_gltf(models).name, None), (write_box_glb(models).name, None)]
    server = create_server(Settings(assets_dir=tmp_path / "assets"), blender_client)
    for path, unit in files:
        arguments = {"file_unit": unit} if unit else {}
        failed, model = call(
            server, "import_model", name=path, path=path, expected_size_mm=list(BOX_MM), **arguments
        )
        assert not failed, path
        code = (
            "import bpy\n"
            f"parts = bpy.data.objects[{model['name']!r}].children\n"
            "result = {'size': [list(p.dimensions) for p in parts],"
            " 'scale': [list(p.matrix_world.to_scale()) for p in parts]}"
        )
        held = blender_client.execute(code).result
        unit_mm = 1000 * scene_scale
        assert [[v * unit_mm for v in size] for size in held["size"]] == [
            pytest.approx(BOX_MM, abs=1e-3)
        ], path
        assert held["scale"] == [pytest.approx([1, 1, 1])], path


def test_an_import_in_the_wrong_unit_fails(blender_client: BlenderClient, tmp_path: Path) -> None:
    write_box_obj(tmp_path / "assets" / "models", "mm")
    server = create_server(Settings(assets_dir=tmp_path / "assets"), blender_client)
    failed, _ = call(
        server,
        "import_model",
        name="box",
        path="box_mm.obj",
        file_unit="m",
        expected_size_mm=list(BOX_MM),
    )
    assert failed


def test_a_texture_renders_at_its_real_size(blender_client: BlenderClient, tmp_path: Path) -> None:
    blender_client.execute(
        "import bpy\n"
        "bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)\n"
        "result = {}"
    )
    textures = tmp_path / "assets" / "textures"
    textures.mkdir(parents=True)
    image = Image.new("RGB", (2, 2), (220, 20, 20))
    image.putpixel((1, 0), (20, 20, 220))
    image.putpixel((1, 1), (20, 20, 220))
    image.save(textures / "halves.png")
    out_dir = Path(__file__).resolve().parents[2] / "out" / "tests" / "shapes"
    server = create_server(
        Settings(assets_dir=tmp_path / "assets", out_dir=out_dir), blender_client
    )
    _, floor = call(server, "create_object", name="floor", shape="plane", size_mm=[1000, 1000])
    failed, painted = call(
        server, "set_material", name=floor["name"], texture="halves.png", texture_size_mm=1000
    )
    assert not failed
    assert painted["texture_size_px"] == [2, 2]
    call(server, "add_light", name="sun", kind="sun", irradiance_w_m2=3)
    call(
        server,
        "create_camera",
        name="phone",
        optics={"focal_length_mm": 50, "sensor_width_mm": 36, "resolution_px": [64, 48]},
        location_mm=[0, -2000, 2000],
        aim={"look_at_mm": [0, 0, 0]},
    )
    failed, shot = call(server, "render_camera", samples=8)
    assert not failed
    # one 1000 mm repeat spans the plane, and box projection lays the image's x along world y on
    # faces that look up, so the two halves meet across the middle, far and near
    with Image.open(shot["image_path"]) as render:
        far = render.convert("RGB").getpixel((32, 16))
        near = render.convert("RGB").getpixel((32, 30))
    assert isinstance(far, tuple)
    assert isinstance(near, tuple)
    assert far[2] > 2 * far[0]
    assert near[0] > 2 * near[2]


def test_a_zoom_narrows_and_enlarges_the_view_and_keeps_the_target_in_its_place(
    blender_client: BlenderClient, tmp_path: Path
) -> None:
    small: dict[str, Any] = {"resolution_px": [70, 50]}
    write_phone(tmp_path, {"tele": {**PHONE_LENS, **small, "zoom_from": 5}}, max_zoom=25)
    server = create_server(Settings(), blender_client)

    def optics(zoom: float) -> dict[str, Any]:
        return {"profile": "phone_one", "zoom": zoom}

    failed, five = call(
        server,
        "create_camera",
        name="phone",
        optics=optics(5),
        location_mm=[0, -2500, 800],
        aim={"look_at_mm": [0, 0, 400], "frame_offset_pct": [70, 50]},
    )
    assert not failed, five
    failed, seven = call(server, "edit_camera", name=five["name"], optics=optics(7))
    assert not failed, seven
    assert seven["sensor_width_mm"] == pytest.approx(five["sensor_width_mm"] / 1.4)
    assert seven["focal_length_mm"] == pytest.approx(five["focal_length_mm"])
    assert seven["frame_offset_pct"] == pytest.approx([70, 50], abs=0.01)
    failed, render = call(server, "render_camera", samples=4)
    assert not failed, render
    camera = json.loads(Path(render["metadata_path"]).read_text())["camera"]
    picked = {key: camera[key] for key in ("profile", "lens", "mode", "zoom", "digital_zoom")}
    assert picked == {
        "profile": "phone_one",
        "lens": "tele",
        "mode": None,
        "zoom": 7,
        "digital_zoom": pytest.approx(1.4),
    }
    assert (camera["resolution_px"], camera["rendered_px"]) == ([70, 50], [50, 36])
    with Image.open(render["image_path"]) as image:
        assert image.size == (70, 50)
