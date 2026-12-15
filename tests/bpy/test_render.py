import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import bpy
import pytest
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from PIL import Image, ImageChops, ImageStat

from syren.blender_side import render as render_module
from syren.blender_side.camera import create_camera, pose_camera
from syren.blender_side.objects import create_box, create_cylinder
from syren.blender_side.render import render_image
from syren.dataset.dataset import add_label_mask, add_visible_boxes, enlarge, try_layout
from syren.formats import FORMATS, ImageFormat

SIZE = (64, 48)


@pytest.fixture(autouse=True)
def scene_with_camera() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    create_box("table", (1200, 750, 740), (0, 0, 0))
    create_camera(
        "cam",
        location_mm=(0, -4000, 1000),
        focal_length_mm=6.9,
        sensor_width_mm=9.6,
        resolution_px=SIZE,
        target_name="table",
        frame_offset_pct=(50, 40),
    )


def render(out: Path, **overrides: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "out_dir": str(out),
        "file_format": "PNG",
        "extension": ".png",
        "settings": {},
        "engine": "CYCLES",
        "samples": 4,
        "device": "CPU",
    }
    info = render_image(**{**args, **overrides})
    mask = add_label_mask(Path(info["metadata_path"]))
    return {**info, "mask_path": mask and str(mask)}


def image_size(path: str) -> tuple[int, int]:
    image = bpy.data.images.load(path)
    try:
        size: Any = image.size
        return int(size[0]), int(size[1])
    finally:
        bpy.data.images.remove(image)


def test_a_png_is_written_at_the_camera_resolution(tmp_path: Path) -> None:
    info = render(tmp_path)
    assert Path(info["image_path"]).read_bytes().startswith(b"\x89PNG")
    assert image_size(info["image_path"]) == SIZE
    assert info["resolution_px"] == list(SIZE)


def test_a_jpeg_is_written_with_its_extension(tmp_path: Path) -> None:
    info = render(tmp_path, file_format="JPEG", extension=".jpg", settings={"quality": 90})
    assert info["image_path"].endswith(".jpg")
    assert Path(info["image_path"]).read_bytes().startswith(b"\xff\xd8")
    assert image_size(info["image_path"]) == SIZE


def test_jpeg_quality_changes_the_file_size(tmp_path: Path) -> None:
    low = render(tmp_path, file_format="JPEG", extension=".jpg", settings={"quality": 5})
    high = render(tmp_path, file_format="JPEG", extension=".jpg", settings={"quality": 100})
    assert Path(low["image_path"]).stat().st_size < Path(high["image_path"]).stat().st_size


def test_renders_are_numbered_in_order_and_never_overwritten(tmp_path: Path) -> None:
    first = render(tmp_path)
    second = render(tmp_path, file_format="JPEG", extension=".jpg", settings={})
    assert (first["number"], second["number"]) == (1, 2)
    assert Path(first["image_path"]).name == "0001.png"
    assert Path(second["image_path"]).name == "0002.jpg"
    assert Path(first["image_path"]).exists()


def test_numbering_continues_after_the_highest_existing_file(tmp_path: Path) -> None:
    folder = tmp_path / "untitled"
    folder.mkdir()
    (folder / "0007.png").write_bytes(b"x")
    assert render(tmp_path)["number"] == 8


def test_two_renders_that_start_at_once_get_different_numbers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "untitled"
    folder.mkdir()
    # both renders list the folder before either has written a file
    monkeypatch.setattr(Path, "iterdir", lambda _self: iter([]))
    first = render_module._reserve_next_image(str(tmp_path), ".png")
    second = render_module._reserve_next_image(str(tmp_path), ".png")
    assert (first[2], second[2]) == (1, 2)
    assert sorted(p.name for p in folder.glob("*.json")) == ["0001.json", "0002.json"]


def test_a_number_is_reserved_by_an_empty_json_before_rendering(tmp_path: Path) -> None:
    _, image, number = render_module._reserve_next_image(str(tmp_path), ".png")
    reservation = image.with_suffix(".json")
    assert (number, image.name) == (1, "0001.png")
    assert reservation.read_bytes() == b""


def test_a_reserved_number_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "untitled"
    folder.mkdir()
    (folder / "0003.json").write_bytes(b"")
    assert render(tmp_path)["number"] == 4


def test_a_failed_render_frees_its_number(tmp_path: Path) -> None:
    with pytest.raises(TypeError):
        render(tmp_path, engine="NO_SUCH_ENGINE")
    assert list((tmp_path / "untitled").iterdir()) == []
    assert render(tmp_path)["number"] == 1


def test_a_failed_render_removes_every_file_of_its_number(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "untitled"
    folder.mkdir()
    (folder / "0001.png").write_bytes(b"kept")

    def broken(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("the depth pass broke")

    monkeypatch.setattr(render_module, "_write_depth", broken)
    with pytest.raises(RuntimeError, match="the depth pass broke"):
        render(tmp_path, depth=True)
    assert sorted(p.name for p in folder.iterdir()) == ["0001.png"]


def test_an_unsaved_project_renders_into_untitled(tmp_path: Path) -> None:
    info = render(tmp_path)
    assert info["project"] == "untitled"
    assert Path(info["image_path"]).parent == tmp_path / "untitled"


def test_a_saved_project_renders_into_a_folder_named_after_it(tmp_path: Path) -> None:
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp_path / "shop.blend"))
    info = render(tmp_path / "out")
    assert info["project"] == "shop"
    assert Path(info["image_path"]).parent == tmp_path / "out" / "shop"


def test_the_metadata_sits_beside_the_image_with_the_camera_and_its_aim(tmp_path: Path) -> None:
    info = render(tmp_path)
    path = Path(info["metadata_path"])
    assert path.name == "0001.json"
    meta = json.loads(path.read_text())
    assert meta["image"] == "0001.png"
    assert (meta["format"], meta["engine"], meta["samples"]) == ("PNG", "CYCLES", 4)
    assert meta["blender_version"].startswith("5.3")
    camera = meta["camera"]
    assert camera["name"] == "cam"
    assert camera["location_mm"] == pytest.approx([0, -4000, 1000])
    assert camera["matrix_world"][0][3] == pytest.approx(0)
    assert camera["matrix_world"][1][3] == pytest.approx(-4000)
    assert camera["focal_length_mm"] == pytest.approx(6.9)
    assert camera["sensor_width_mm"] == pytest.approx(9.6)
    assert camera["resolution_px"] == list(SIZE)
    intrinsics = camera["intrinsics_px"]
    assert intrinsics["fx"] == pytest.approx(6.9 / 9.6 * SIZE[0])
    assert intrinsics["fy"] == pytest.approx(intrinsics["fx"])
    assert (intrinsics["cx"], intrinsics["cy"]) == (SIZE[0] / 2, SIZE[1] / 2)
    assert meta["target"]["name"] == "table"
    assert meta["target"]["frame_offset_pct"] == pytest.approx([50, 40])
    assert meta["target"]["point_mm"] == pytest.approx([0, 0, 370], abs=1e-3)


def test_a_camera_that_was_not_aimed_has_no_target_in_the_metadata(tmp_path: Path) -> None:
    create_camera("free", (0, 0, 1500), 6.9, 9.6, SIZE)
    meta = json.loads(Path(render(tmp_path, camera_name="free")["metadata_path"]).read_text())
    assert meta["target"] is None


def test_a_named_camera_is_rendered_and_the_scene_is_left_as_it_was(tmp_path: Path) -> None:
    create_camera("other", (0, 0, 1500), 6.9, 9.6, (32, 24))
    scene = bpy.context.scene
    scene.camera = bpy.data.objects["cam"]
    scene.render.resolution_x, scene.render.resolution_y = 10, 10
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.filepath = "keep"
    scene.render.image_settings.file_format = "BMP"
    info = render(tmp_path, camera_name="other")
    assert image_size(info["image_path"]) == (32, 24)
    assert scene.camera is bpy.data.objects["cam"]
    assert scene.render.engine == "BLENDER_WORKBENCH"
    assert scene.render.filepath == "keep"
    assert scene.render.image_settings.file_format == "BMP"
    assert (scene.render.resolution_x, scene.render.resolution_y) == (10, 10)


@pytest.mark.parametrize("name", ["ghost", "table"])
def test_an_unknown_or_non_camera_object_writes_nothing(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError, match=name):
        render(tmp_path, camera_name=name)
    assert list(tmp_path.iterdir()) == []


def test_rendering_without_any_camera_is_an_error(tmp_path: Path) -> None:
    bpy.context.scene.camera = None
    with pytest.raises(ValueError, match="camera"):
        render(tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.gpu
@pytest.mark.parametrize("engine", ["BLENDER_WORKBENCH", "BLENDER_EEVEE"])
def test_the_other_engines_render_where_opengl_is_available(tmp_path: Path, engine: str) -> None:
    info = render(tmp_path, engine=engine)
    assert image_size(info["image_path"]) == SIZE


@pytest.mark.gpu
def test_cycles_renders_on_the_gpu_when_one_is_present(tmp_path: Path) -> None:
    try:
        info = render(tmp_path, device="GPU")
    except ValueError as exc:
        pytest.skip(str(exc))
    assert image_size(info["image_path"]) == SIZE


class FakeCyclesPreferences:
    def __init__(self, supported: tuple[str, ...], devices: list[SimpleNamespace]) -> None:
        self.supported = supported
        self.devices = devices
        self.chosen = "NONE"

    @property
    def compute_device_type(self) -> str:
        return self.chosen

    @compute_device_type.setter
    def compute_device_type(self, kind: str) -> None:
        if kind not in self.supported:
            raise TypeError(kind)
        self.chosen = kind

    def refresh_devices(self) -> None:
        pass


def fake_gpus(monkeypatch: pytest.MonkeyPatch, *kinds: str) -> FakeCyclesPreferences:
    devices = [SimpleNamespace(type=kind, use=False) for kind in ("CPU", *kinds)]
    cycles = FakeCyclesPreferences(("CUDA", "HIP", "ONEAPI"), devices)
    addons = {"cycles": SimpleNamespace(preferences=cycles)}
    context = SimpleNamespace(preferences=SimpleNamespace(addons=addons))
    monkeypatch.setattr(render_module, "bpy", SimpleNamespace(context=context))
    return cycles


def test_the_first_gpu_type_with_a_device_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    cycles = fake_gpus(monkeypatch, "HIP", "HIP", "ONEAPI")
    render_module._use_gpu()
    assert cycles.compute_device_type == "HIP"
    assert [d.type for d in cycles.devices if d.use] == ["HIP", "HIP"]


def test_asking_for_a_gpu_without_one_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    cycles = fake_gpus(monkeypatch)
    with pytest.raises(ValueError, match="no gpu device"):
        render_module._use_gpu()
    assert not any(d.use for d in cycles.devices)


def test_cycles_is_set_to_the_gpu_only_when_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(render_module, "_use_gpu", lambda: calls.append("gpu"))
    scene: Any = bpy.context.scene
    render_module._set_samples(scene, "CYCLES", 4, "GPU")
    assert (scene.cycles.device, calls) == ("GPU", ["gpu"])
    render_module._set_samples(scene, "CYCLES", 4, "CPU")
    assert (scene.cycles.device, calls) == ("CPU", ["gpu"])


def test_eevee_gets_the_sample_count() -> None:
    scene: Any = bpy.context.scene
    render_module._set_samples(scene, "BLENDER_EEVEE", 7, "CPU")
    assert scene.eevee.taa_render_samples == 7


def test_the_metadata_records_the_profile_lens_and_aperture(tmp_path: Path) -> None:
    create_camera(
        "phone",
        location_mm=(0, -4000, 1000),
        focal_length_mm=5.1,
        sensor_width_mm=6.79,
        resolution_px=SIZE,
        target_name="table",
        f_number=1.6,
        profile="iphone_13",
        lens="main",
        mode="48mp",
        zoom=7,
        digital_zoom=1.4,
    )
    meta = json.loads(Path(render(tmp_path, camera_name="phone")["metadata_path"]).read_text())
    camera = meta["camera"]
    assert (camera["profile"], camera["lens"]) == ("iphone_13", "main")
    assert camera["mode"] == "48mp"
    assert (camera["zoom"], camera["digital_zoom"]) == (7, 1.4)
    assert camera["f_number"] == pytest.approx(1.6)
    assert camera["focus_distance_mm"] == pytest.approx(4000, rel=0.02)


def test_a_camera_without_a_profile_or_aperture_records_nulls(tmp_path: Path) -> None:
    camera = json.loads(Path(render(tmp_path)["metadata_path"]).read_text())["camera"]
    assert camera["profile"] is None
    assert camera["lens"] is None
    assert camera["mode"] is None
    assert (camera["zoom"], camera["digital_zoom"]) == (None, None)
    assert camera["f_number"] is None
    assert camera["focus_distance_mm"] is None


def metadata(info: dict[str, Any]) -> dict[str, Any]:
    return json.loads(Path(info["metadata_path"]).read_text())


def test_equal_labels_share_an_id_and_objects_get_their_own(tmp_path: Path) -> None:
    create_box("chair b", (400, 400, 800), (900, 0, 0), label="chair")
    create_box("chair a", (400, 400, 800), (-900, 0, 0), label="chair")
    create_box("bin", (200, 200, 300), (0, 900, 0), label="bin")
    meta = metadata(render(tmp_path))
    assert meta["labels"] == {"bin": 1, "chair": 2}
    assert [(o["id"], o["name"], o["label"]) for o in meta["objects"]] == [
        (1, "bin", "bin"),
        (2, "chair a", "chair"),
        (3, "chair b", "chair"),
    ]


def test_a_part_points_to_its_nearest_labelled_ancestor(tmp_path: Path) -> None:
    create_box("desk", (1000, 500, 40), (0, 0, 700), label="desk")
    create_box("frame", (900, 400, 20), (0, 0, 680), parent_name="desk")
    create_box("leg", (50, 50, 680), (400, 200, 0), parent_name="frame", label="desk_leg")
    objects = {o["name"]: o for o in metadata(render(tmp_path))["objects"]}
    assert set(objects) == {"desk", "leg"}
    assert objects["desk"]["parent_id"] is None
    assert objects["leg"]["parent_id"] == objects["desk"]["id"]


def test_a_scene_without_labels_lists_none(tmp_path: Path) -> None:
    meta = metadata(render(tmp_path))
    assert (meta["labels"], meta["objects"]) == ({}, [])


def test_too_many_labels_is_an_error_and_writes_nothing(tmp_path: Path) -> None:
    for number in range(256):
        create_box(f"box {number}", (1, 1, 1), (0, 0, 0), label=f"label {number}")
    with pytest.raises(ValueError, match="255 labels"):
        render(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_too_many_labelled_objects_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(render_module, "MAX_OBJECTS", 1)
    create_box("a", (1, 1, 1), (0, 0, 0), label="box")
    create_box("b", (1, 1, 1), (0, 0, 0), label="box")
    with pytest.raises(ValueError, match="1 labelled objects"):
        render(tmp_path)


def mask_ids(info: dict[str, Any], key: str) -> Counter[int]:
    with Image.open(info[key]) as image:
        assert image.size == SIZE
        assert image.mode == ("L" if key == "mask_path" else "I;16")
        return Counter(memoryview(image.tobytes()).cast("B" if image.mode == "L" else "H"))


def mask_id_at(info: dict[str, Any], key: str, name: str) -> int:
    scene, obj = bpy.context.scene, bpy.data.objects[name]
    centre = obj.matrix_world @ (sum((Vector(c) for c in obj.bound_box), Vector()) / 8)
    x, y, _ = world_to_camera_view(scene, bpy.data.objects["cam"], centre)
    with Image.open(info[key]) as image:
        value: Any = image.getpixel((int(x * SIZE[0]), int((1 - y) * SIZE[1])))
        return value


def two_chairs_and_a_bin() -> None:
    bpy.data.objects.remove(bpy.data.objects["table"])
    create_box("chair a", (400, 400, 800), (-1500, 0, 0), label="chair")
    create_box("chair b", (400, 400, 800), (-700, 0, 0), label="chair")
    create_box("bin", (300, 300, 500), (0, 0, 0), label="bin")


def test_the_masks_hold_the_label_and_the_object_of_every_pixel(tmp_path: Path) -> None:
    two_chairs_and_a_bin()
    info = render(tmp_path)
    meta = metadata(info)
    assert (meta["mask"], meta["object_mask"]) == ("0001_mask.png", "0001_objects.png")
    assert Path(info["mask_path"]).parent == Path(info["image_path"]).parent
    ids = {o["name"]: o["id"] for o in meta["objects"]}
    for name, label in (("chair a", "chair"), ("chair b", "chair"), ("bin", "bin")):
        assert mask_id_at(info, "mask_path", name) == meta["labels"][label]
        assert mask_id_at(info, "object_mask_path", name) == ids[name]
    assert set(mask_ids(info, "mask_path")) == {0, 1, 2}
    assert set(mask_ids(info, "object_mask_path")) == {0, 1, 2, 3}


def test_blender_renders_one_mask_and_not_the_label_mask(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    two_chairs_and_a_bin()
    real, rendered = render_module._render_png, []

    def count(scene: Any, path: Path, *rest: Any) -> None:
        rendered.append(path.name)
        real(scene, path, *rest)

    monkeypatch.setattr(render_module, "_render_png", count)
    render(tmp_path)
    assert rendered == ["0001_objects.png"]


def test_the_object_mask_can_be_left_out(tmp_path: Path) -> None:
    two_chairs_and_a_bin()
    info = render(tmp_path, object_mask=False)
    assert (info["mask_path"], info["object_mask_path"]) == (None, None)
    meta = metadata(info)
    assert (meta["mask"], meta["object_mask"]) == (None, None)
    assert meta["labels"] == {"bin": 1, "chair": 2}
    assert [o["name"] for o in meta["objects"]] == ["bin", "chair a", "chair b"]
    assert sorted(p.name for p in (tmp_path / "untitled").iterdir()) == ["0001.json", "0001.png"]


def test_an_unlabelled_part_counts_as_its_labelled_parent(tmp_path: Path) -> None:
    bpy.data.objects["table"]["label"] = "table"
    create_box("top", (1200, 750, 40), (0, 0, 740), parent_name="table")
    with_part = mask_ids(render(tmp_path), "mask_path")
    bpy.data.objects.remove(bpy.data.objects["top"])
    without = mask_ids(render(tmp_path), "mask_path")
    assert set(with_part) == {0, 1}
    assert with_part[1] > without[1]


def test_an_unlabelled_object_hides_what_is_behind_it(tmp_path: Path) -> None:
    bpy.data.objects["table"]["label"] = "table"
    seen = mask_ids(render(tmp_path), "mask_path")
    create_box("wall", (600, 20, 2000), (0, -1000, 0))
    hidden = mask_ids(render(tmp_path), "mask_path")
    assert 0 < hidden[1] < seen[1]


def test_masks_stay_exact_out_of_focus_and_for_every_possible_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    two_chairs_and_a_bin()
    camera: Any = bpy.data.objects["cam"].data
    dof = camera.dof
    dof.use_dof, dof.aperture_fstop, dof.focus_distance = True, 0.01, 0.5
    sharp = mask_ids(render(tmp_path), "object_mask_path")
    real = render_module._label_ids

    def high_ids(scene: Any) -> Any:
        labels, numbers = real(scene)
        return (
            {name: number + 253 for name, number in labels.items()},
            {obj: number + 32764 for obj, number in numbers.items()},
        )

    monkeypatch.setattr(render_module, "_label_ids", high_ids)
    info = render(tmp_path)
    assert set(mask_ids(info, "mask_path")) == {0, 254, 255}
    assert mask_ids(info, "object_mask_path") == {
        (number + 32764 if number else 0): count for number, count in sharp.items()
    }
    assert dof.use_dof


def test_rendering_ground_truth_leaves_the_scene_as_it_was(tmp_path: Path) -> None:
    two_chairs_and_a_bin()
    bpy.data.objects["bin"].pass_index = 7
    scene = bpy.context.scene
    render(tmp_path, depth=True, normals=True)
    assert bpy.data.objects["bin"].pass_index == 7
    assert bpy.data.objects["chair a"].pass_index == 0
    assert list(bpy.data.scenes) == [scene]
    assert len(bpy.data.node_groups) == 0
    assert not scene.view_layers[0].use_pass_object_index
    assert not scene.view_layers[0].use_pass_z
    assert not scene.view_layers[0].use_pass_normal


def test_a_scene_without_labels_writes_only_the_image_and_its_json(tmp_path: Path) -> None:
    info = render(tmp_path)
    assert (info["mask_path"], info["object_mask_path"]) == (None, None)
    meta = metadata(info)
    assert (meta["mask"], meta["object_mask"]) == (None, None)
    assert (info["depth_path"], meta["depth"], meta["depth_unit_mm"]) == (None, None, None)
    assert (info["normals_path"], meta["normals"]) == (None, None)
    assert sorted(p.name for p in (tmp_path / "untitled").iterdir()) == ["0001.json", "0001.png"]


@pytest.mark.parametrize("kind", ["mask", "objects", "depth", "normals"])
def test_a_file_left_behind_is_never_overwritten(tmp_path: Path, kind: str) -> None:
    folder = tmp_path / "untitled"
    folder.mkdir()
    (folder / f"0007_{kind}.png").write_bytes(b"x")
    assert render(tmp_path)["number"] == 8


def test_the_samples_for_layout_scripts_look_like_real_renders(tmp_path: Path) -> None:
    meta = metadata(render(tmp_path))
    sample = try_layout(lambda _render, _out: None).sample
    assert sample.camera.keys() == meta["camera"].keys()
    assert sample.camera["intrinsics_px"].keys() == meta["camera"]["intrinsics_px"].keys()
    assert sample.camera["frame"].keys() == meta["camera"]["frame"].keys()
    assert sample.target is not None
    assert sample.target.keys() == meta["target"].keys()


def look_along_y() -> None:
    bpy.data.objects.remove(bpy.data.objects["table"])
    create_camera("level", (0, 0, 1000), 6.9, 9.6, SIZE, look_at_mm=(0, 1000, 1000))


def depth_values(info: dict[str, Any]) -> list[int]:
    with Image.open(info["depth_path"]) as image:
        assert (image.size, image.mode) == (SIZE, "I;16")
        return list(memoryview(image.tobytes()).cast("H"))


def test_depth_is_the_distance_along_the_view_in_half_millimetres(tmp_path: Path) -> None:
    look_along_y()
    create_box("wall", (20000, 100, 20000), (0, 3000.6 + 50, -9000))
    info = render(tmp_path, depth=True)
    # the same in the corners, where the ray is a third longer
    assert set(depth_values(info)) == {6001}
    assert Path(info["depth_path"]).name == "0001_depth.png"
    meta = metadata(info)
    assert (meta["depth"], meta["depth_unit_mm"]) == ("0001_depth.png", 0.5)


def test_depth_is_zero_without_a_surface_or_beyond_the_limit(tmp_path: Path) -> None:
    look_along_y()
    create_box("last", (8000, 100, 60000), (-5000, 32767.4 + 50, -30000))
    create_box("too far", (8000, 100, 60000), (5000, 32768.1 + 50, -30000))
    assert set(depth_values(render(tmp_path, depth=True))) == {0, 65535}


def test_normals_are_relative_to_a_turned_camera(tmp_path: Path) -> None:
    create_camera("corner", (2500, -3500, 2600), 6.9, 9.6, SIZE, target_name="table")
    info = render(tmp_path, normals=True)
    assert Path(info["normals_path"]).name == metadata(info)["normals"] == "0001_normals.png"
    matrix: Any = bpy.data.objects["corner"].matrix_world
    axes = [Vector(column[:3]) for column in matrix.col[:3]]
    faces = [Vector(face) for face in ((0, -1, 0), (1, 0, 0), (0, 0, 1))]
    expected = [tuple(127.5 * (face.dot(axis) + 1) for axis in axes) for face in faces]
    with Image.open(info["normals_path"]) as image:
        assert (image.size, image.mode) == (SIZE, "RGB")
        data = image.tobytes()
    (background, _), *seen = Counter(zip(*[iter(data)] * 3, strict=True)).most_common()
    assert background == (128, 128, 128)
    assert len(seen) == 3
    for face in expected:
        assert any(colour == pytest.approx(face, abs=1) for colour, _ in seen)


def full_boxes(info: dict[str, Any]) -> dict[str, Any]:
    return {entry["name"]: entry["full_box_px"] for entry in metadata(info)["objects"]}


def test_a_full_box_also_covers_what_is_hidden_or_outside_the_image(tmp_path: Path) -> None:
    look_along_y()
    create_box("crate", (1000, 1000, 1000), (0, 2500, 500), label="crate")
    create_box("cut", (1000, 1000, 1000), (2000, 2500, 500), label="crate")
    create_box("wall", (5000, 10, 1000), (0, 1000, 0))
    # 46 px of focal length, so a metre is 23 px wide at 2 m and 15.3 px at 3 m
    boxes = full_boxes(render(tmp_path, boxes=True))
    assert boxes["crate"] == pytest.approx([20.5, 12.5, 43.5, 35.5], abs=0.02)
    assert boxes["cut"] == pytest.approx([55, 12.5, 89.5, 35.5], abs=0.02)


def test_a_full_box_covers_the_unlabelled_parts_only(tmp_path: Path) -> None:
    look_along_y()
    group: Any = bpy.data.objects.new("group", None)
    group["label"] = "stand"
    bpy.context.scene.collection.objects.link(group)
    create_box("post", (1000, 1000, 1000), (0, 2500, 500), parent_name="group")
    create_box("arm", (3000, 100, 100), (0, 2500, 900), parent_name="group", label="arm")
    create_box("unused", (4000, 100, 100), (0, 2500, 900), parent_name="group")
    bpy.data.objects["unused"].hide_render = True
    boxes = full_boxes(render(tmp_path, boxes=True))
    assert boxes["group"] == pytest.approx([20.5, 12.5, 43.5, 35.5], abs=0.02)
    assert boxes["arm"][0] < 20


def test_an_object_without_a_shape_or_partly_behind_the_camera_has_no_full_box(
    tmp_path: Path,
) -> None:
    look_along_y()
    empty: Any = bpy.data.objects.new("empty", None)
    empty["label"] = "marker"
    bpy.context.scene.collection.objects.link(empty)
    create_box("floor", (4000, 4000, 10), (0, 1000, 0), label="floor")
    assert full_boxes(render(tmp_path, boxes=True)) == {"empty": None, "floor": None}


def test_boxes_are_left_out_unless_asked_for(tmp_path: Path) -> None:
    two_chairs_and_a_bin()
    assert all(o.keys().isdisjoint({"full_box_px"}) for o in metadata(render(tmp_path))["objects"])


def both_boxes(info: dict[str, Any], name: str) -> tuple[list[float], list[float]]:
    add_visible_boxes(Path(info["metadata_path"]))
    entry = next(o for o in metadata(info)["objects"] if o["name"] == name)
    return entry["box_px"], entry["full_box_px"]


def test_both_boxes_agree_until_something_hides_the_object(tmp_path: Path) -> None:
    look_along_y()
    create_cylinder("drum", 900, 900, (200, 2500, 600), label="drum")
    visible, full = both_boxes(render(tmp_path, boxes=True), "drum")
    assert visible == pytest.approx(full, abs=1)
    create_box("wall", (4000, 10, 1000), (0, 1500, 0))
    hidden, still_full = both_boxes(render(tmp_path, boxes=True), "drum")
    assert still_full == full
    assert hidden[3] < visible[3] - 5
    create_box("screen", (4000, 10, 4000), (0, 1400, 0))
    assert both_boxes(render(tmp_path, boxes=True), "drum") == (None, full)


@pytest.mark.parametrize("asked", [{}, {"depth": True}, {"normals": True}])
def test_a_failed_ground_truth_render_leaves_the_scene_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, asked: dict[str, bool]
) -> None:
    if not asked:
        bpy.data.objects["table"]["label"] = "table"
    camera: Any = bpy.data.objects["cam"].data
    camera.dof.use_dof = True

    def fail(*_args: object) -> None:
        raise RuntimeError("out of memory")

    monkeypatch.setattr(render_module, "_render_png", fail)
    with pytest.raises(RuntimeError, match="memory"):
        render(tmp_path, **asked)
    assert camera.dof.use_dof
    assert bpy.data.objects["table"].pass_index == 0
    assert (len(bpy.data.scenes), len(bpy.data.node_groups)) == (1, 0)


SQUARE: dict[str, Any] = {
    "sensor_width_mm": 7.2,
    "resolution_px": (48, 48),
    "frame": {"sensor_width_mm": 9.6, "resolution_px": [64, 48], "crop": {"aspect_ratio": 1}},
}


def test_the_json_holds_the_full_frame_and_the_crop(tmp_path: Path) -> None:
    whole = metadata(render(tmp_path))["camera"]
    assert whole["frame"] == {
        "sensor_width_mm": pytest.approx(9.6),
        "resolution_px": [64, 48],
        "portrait": False,
        "crop": None,
        "detail_width_px": None,
    }
    assert whole["rendered_px"] == whole["resolution_px"]
    pose_camera("cam", **SQUARE)
    cut = metadata(render(tmp_path))["camera"]
    assert cut["frame"] == SQUARE["frame"]
    assert cut["resolution_px"] == [48, 48]
    assert cut["intrinsics_px"]["fx"] == pytest.approx(whole["intrinsics_px"]["fx"])


def test_a_cropped_render_is_the_centre_of_the_full_one(tmp_path: Path) -> None:
    bpy.data.objects["table"]["label"] = "table"
    pose_camera("cam", frame_offset_pct=(0, 0))
    full = render(tmp_path, samples=64)
    pose_camera("cam", **SQUARE)
    cut = render(tmp_path, samples=64)
    centre = (8, 0, 56, 48)
    with Image.open(full["object_mask_path"]) as whole, Image.open(cut["object_mask_path"]) as part:
        assert part.size == (48, 48)
        assert part.tobytes() == whole.crop(centre).tobytes()
        assert len(set(part.tobytes())) > 1
    with Image.open(full["image_path"]) as whole, Image.open(cut["image_path"]) as part:
        differences = ImageChops.difference(part.convert("RGB"), whole.crop(centre).convert("RGB"))
        # cycles noise differs between the two, the picture does not
        assert max(ImageStat.Stat(differences).mean) < 3


def half(**changes: Any) -> dict[str, Any]:
    frame = {"sensor_width_mm": 9.6, "resolution_px": [64, 48], "detail_width_px": 32}
    pose = {"sensor_width_mm": 9.6, "resolution_px": SIZE, **changes}
    return {**pose, "frame": {**frame, "portrait": False, "crop": None}}


@pytest.mark.parametrize(
    ("changes", "detail", "rendered"),
    [
        ({}, 32, [32, 24]),
        ({"resolution_px": (48, 64), "sensor_width_mm": 7.2}, 32, [24, 32]),
        ({"resolution_px": (64, 33)}, 32, [32, 16]),
        ({"resolution_px": (6, 48), "sensor_width_mm": 1.2}, 32, [4, 24]),
        ({}, 64, [64, 48]),
        ({}, 100, [64, 48]),
    ],
    ids=["full", "upright", "cropped", "least blender renders", "enough detail", "small preview"],
)
def test_part_of_a_sensor_is_rendered_with_the_pixels_it_has(
    tmp_path: Path, changes: dict[str, Any], detail: int, rendered: list[int]
) -> None:
    pose = half(**changes)
    pose["frame"]["detail_width_px"] = detail
    pose_camera("cam", **pose)
    info = render(tmp_path)
    assert image_size(info["image_path"]) == tuple(rendered)
    camera = metadata(info)["camera"]
    assert camera["resolution_px"] == camera["rendered_px"] == info["resolution_px"] == rendered
    if detail == 32:
        assert info["enlarge"]["size_px"] == list(pose["resolution_px"])
    else:
        assert info["enlarge"] is None


def test_an_image_to_enlarge_is_written_without_loss(tmp_path: Path) -> None:
    scene: Any = bpy.context.scene
    scene.render.image_settings.quality = 71
    scene.render.image_settings.color_depth = "16"
    pose_camera("cam", **half())
    info = render(tmp_path, file_format="JPEG", extension=".jpg")
    assert Path(info["image_path"]).name == metadata(info)["image"] == "0001.png"
    assert (info["format"], metadata(info)["format"]) == ("PNG", "PNG")
    assert info["enlarge"] == {"size_px": list(SIZE), "quality": 71}
    with Image.open(info["image_path"]) as image:
        assert image.mode == "RGB"
    assert scene.render.image_settings.color_depth == "16"


@pytest.mark.parametrize("size", [(64, 48), (64, 33)])
def test_an_enlarged_image_shows_every_point_where_the_json_says(
    tmp_path: Path, size: tuple[int, int]
) -> None:
    pin = create_box("pin", (500, 100, 500), (300, 0, 900))
    bpy.data.objects[pin["name"]]["label"] = "pin"
    pose_camera("cam", frame_offset_pct=(0, 0), **half(resolution_px=size))
    info = render(tmp_path, boxes=True, depth=True, normals=True)
    path = Path(info["metadata_path"])
    image = enlarge(path, size, FORMATS[ImageFormat.PNG], 90)
    add_visible_boxes(path)
    render_json = json.loads(path.read_text())
    files = [image, *(tmp_path / "untitled" / render_json[k] for k in ("object_mask", "depth"))]
    for file in files:
        with Image.open(file) as opened:
            assert opened.size == size
    (entry,) = render_json["objects"]
    camera = bpy.data.objects["cam"]
    assert render_json["camera"]["rendered_px"] == [32, round(size[1] / 2)]
    seen = render_json["camera"]["intrinsics_px"]
    view = camera.matrix_world.normalized().inverted() @ Vector((0.3, -0.05, 1.15))
    point = (seen["cx"] - seen["fx"] * view.x / view.z, seen["cy"] + seen["fy"] * view.y / view.z)
    with Image.open(tmp_path / "untitled" / render_json["object_mask"]) as ids:
        assert ids.getpixel((int(point[0]), int(point[1]))) == entry["id"]
    # the mask has steps of two pixels, one of the sensor
    assert entry["box_px"] == pytest.approx(entry["full_box_px"], abs=2)
