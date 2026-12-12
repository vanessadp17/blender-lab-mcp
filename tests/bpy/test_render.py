import json
from pathlib import Path
from typing import Any

import bpy
import pytest

from blender_lab.blender_side import render as render_module
from blender_lab.blender_side.camera import create_camera
from blender_lab.blender_side.objects import create_box
from blender_lab.blender_side.render import render_image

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
    return render_image(**{**args, **overrides})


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
    )
    meta = json.loads(Path(render(tmp_path, camera_name="phone")["metadata_path"]).read_text())
    camera = meta["camera"]
    assert (camera["profile"], camera["lens"]) == ("iphone_13", "main")
    assert camera["f_number"] == pytest.approx(1.6)
    assert camera["focus_distance_mm"] == pytest.approx(4000, rel=0.02)


def test_a_camera_without_a_profile_or_aperture_records_nulls(tmp_path: Path) -> None:
    camera = json.loads(Path(render(tmp_path)["metadata_path"]).read_text())["camera"]
    assert camera["profile"] is None
    assert camera["lens"] is None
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
