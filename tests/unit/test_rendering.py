import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from syren.bridge.client import BlenderClient
from syren.dataset.dataset import default_layout
from syren.formats import ImageFormat
from syren.rendering import MASKS, RenderOptions, add_image, render_image
from tests.unit.fake_blender import FakeBlender, arguments, ok, renders_a_chair


def render(tmp_path: Path, **options: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    with FakeBlender(renders_a_chair) as fake:
        client = BlenderClient("127.0.0.1", fake.port, 1.0)
        info = render_image(client, tmp_path, RenderOptions(**options), timeout=5)
    return info, arguments(fake.requests[0])


def test_an_image_can_be_rendered_and_added_in_two_steps(tmp_path: Path) -> None:
    info, _ = render(tmp_path / "staging")
    added = add_image(Path(info["metadata_path"]), tmp_path / "shop" / "chairs", default_layout)
    assert added == {
        "project": "shop",
        "dataset": "chairs",
        "dataset_path": str(tmp_path / "shop" / "chairs"),
        "number": 1,
        "name": "shop_chairs_img_1",
        "labels": ["chair"],
    }
    assert (tmp_path / "shop" / "chairs" / "masks" / "shop_chairs_img_1.png").is_file()


@pytest.mark.parametrize(
    ("needs", "asked", "kept"),
    [
        (frozenset[str](), (False, False, False, False), (False, False)),
        (MASKS, (True, False, False, False), (True, True)),
        (frozenset({"object_mask"}), (True, False, False, False), (False, True)),
        (frozenset({"objects"}), (True, False, False, False), (False, True)),
        (frozenset({"objects", "box"}), (True, False, False, False), (False, False)),
        (frozenset({"full_box"}), (False, False, False, True), (False, False)),
        (frozenset({"depth", "normals"}), (False, True, True, False), (False, False)),
    ],
)
def test_blender_is_asked_only_for_what_is_needed(
    tmp_path: Path,
    needs: frozenset[str],
    asked: tuple[bool, bool, bool, bool],
    kept: tuple[bool, bool],
) -> None:
    info, sent = render(tmp_path, needs=needs)
    assert (sent["object_mask"], sent["depth"], sent["normals"], sent["boxes"]) == asked
    assert (info["mask_path"] is not None, info["object_mask_path"] is not None) == kept


def test_the_format_and_its_quality_go_to_blender(tmp_path: Path) -> None:
    _, sent = render(tmp_path, format=ImageFormat.JPEG, quality=80, camera_name="phone")
    assert (sent["file_format"], sent["settings"]) == ("JPEG", {"quality": 80})
    assert sent["camera_name"] == "phone"


def test_options_that_do_not_fit_fail_before_blender_is_called(tmp_path: Path) -> None:
    client = BlenderClient("127.0.0.1", 1, 1.0)
    with pytest.raises(ValueError, match="png does not take quality"):
        render_image(client, tmp_path, RenderOptions(quality=80), timeout=5)


def test_the_shared_code_does_not_need_mcp() -> None:
    code = (
        "import sys, syren.rendering; print([m for m in sys.modules if m.split('.')[0] == 'mcp'])"
    )
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert run.stdout.strip() == "[]"


def renders_small(request: dict[str, Any]) -> list[bytes]:
    folder = Path(arguments(request)["out_dir"]) / "shop"
    folder.mkdir(parents=True)
    picture = Image.new("RGB", (4, 2))
    picture.paste((255, 255, 255), (2, 0, 4, 2))
    picture.save(folder / "0001.png")
    ids = [0, 300, 300, 2, 0, 300, 2, 2]
    for kind, values in (("objects", ids), ("depth", [1000 * i for i in range(8)])):
        data = b"".join(value.to_bytes(2, "little") for value in values)
        Image.frombytes("I;16", (4, 2), data).save(folder / f"0001_{kind}.png")
    picture.save(folder / "0001_normals.png")
    chair = {"id": 300, "name": "chair", "label": "chair", "full_box_px": [1, -0.5, 3, 2]}
    table = {"id": 2, "name": "table", "label": "table", "full_box_px": None}
    render = {
        "image": "0001.png",
        "format": "PNG",
        "mask": None,
        **{key: f"0001_{key}.png" for key in ("depth", "normals")},
        "object_mask": "0001_objects.png",
        "camera": {
            "resolution_px": [4, 2],
            "rendered_px": [4, 2],
            "intrinsics_px": {"fx": 3, "fy": 3, "cx": 2, "cy": 1},
        },
        "labels": {"chair": 1, "table": 2},
        "objects": [chair, table],
    }
    (folder / "0001.json").write_text(json.dumps(render))
    info = {
        "image_path": str(folder / "0001.png"),
        "object_mask_path": str(folder / "0001_objects.png"),
        "depth_path": str(folder / "0001_depth.png"),
        "normals_path": str(folder / "0001_normals.png"),
        "metadata_path": str(folder / "0001.json"),
        "format": "PNG",
        "resolution_px": [4, 2],
        "enlarge": {"size_px": [12, 5], "quality": 90},
    }
    return ok(info)(request)


def enlarged(tmp_path: Path, **options: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    with FakeBlender(renders_small) as fake:
        client = BlenderClient("127.0.0.1", fake.port, 1.0)
        needs = MASKS | {"box", "full_box", "depth", "normals"}
        info = render_image(client, tmp_path, RenderOptions(needs=needs, **options), timeout=5)
    return info, json.loads(Path(info["metadata_path"]).read_text())


def pixels(path: str) -> list[int]:
    with Image.open(path) as image:
        assert image.size == (12, 5)
        data = image.tobytes()
        return list(memoryview(data).cast("B" if image.mode != "I;16" else "H"))


def test_every_file_of_a_render_is_enlarged_to_the_same_size(tmp_path: Path) -> None:
    info, _ = enlarged(tmp_path)
    assert info["resolution_px"] == [12, 5]
    assert "enlarge" not in info
    assert len(set(pixels(info["image_path"]))) > 2
    assert set(pixels(info["object_mask_path"])) == {0, 2, 300}
    assert set(pixels(info["mask_path"])) == {0, 1, 2}
    assert set(pixels(info["depth_path"])) == {1000 * i for i in range(8)}
    assert set(pixels(info["normals_path"])) == {0, 255}


def test_the_json_of_an_enlarged_render_is_measured_in_its_pixels(tmp_path: Path) -> None:
    _, render = enlarged(tmp_path)
    assert render["camera"] == {
        "resolution_px": [12, 5],
        "rendered_px": [4, 2],
        "intrinsics_px": {"fx": 9, "fy": 7.5, "cx": 6, "cy": 2.5},
    }
    chair, table = render["objects"]
    assert chair["full_box_px"] == [3, -1.25, 9, 5]
    assert table["full_box_px"] is None
    assert (chair["box_px"], table["box_px"]) == ([3, 0, 9, 5], [6, 0, 12, 5])


@pytest.mark.parametrize("quality", [None, 20])
def test_an_enlarged_jpeg_is_compressed_once(tmp_path: Path, quality: int | None) -> None:
    info, render = enlarged(tmp_path, format=ImageFormat.JPEG, quality=quality)
    assert (info["format"], render["format"]) == ("JPEG", "JPEG")
    assert render["image"] == "0001.jpg"
    assert info["image_path"] == str(tmp_path / "shop" / "0001.jpg")
    with Image.open(info["image_path"]) as image:
        assert (image.format, image.size) == ("JPEG", (12, 5))
        tables: Any = image
        coarse = max(tables.quantization[0])
    assert (coarse > 100) == (quality == 20)
    assert not (tmp_path / "shop" / "0001.png").exists()
