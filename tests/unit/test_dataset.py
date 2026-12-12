import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from blender_lab.dataset import build_index

SIZE = (4, 2)
CAMERA = {"name": "cam", "resolution_px": list(SIZE)}
SCENE = {"chair": 1, "lamp": 2, "table": 3}
OBJECTS = [
    {"id": 1, "name": "chair a", "label": "chair", "parent_id": None},
    {"id": 2, "name": "chair b", "label": "chair", "parent_id": None},
    {"id": 300, "name": "table", "label": "table", "parent_id": None},
    {"id": 4, "name": "lamp", "label": "lamp", "parent_id": None},
]


def add_plain(folder: Path, number: int, **extra: Any) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", SIZE, (number, 0, 0)).save(folder / f"{number:04d}.png")
    path = folder / f"{number:04d}.json"
    path.write_text(json.dumps({"image": f"{number:04d}.png", "camera": CAMERA, **extra}))
    return path


def add_masked(
    folder: Path,
    number: int,
    labels: dict[str, int] | None = None,
    pixels: tuple[int, ...] = (0, 0, 1, 1, 3, 3, 1, 0),
    objects: tuple[int, ...] = (0, 0, 1, 1, 300, 300, 2, 0),
) -> Path:
    stem = f"{number:04d}"
    path = add_plain(
        folder,
        number,
        mask=f"{stem}_mask.png",
        object_mask=f"{stem}_objects.png",
        labels=labels or SCENE,
        objects=OBJECTS,
    )
    Image.frombytes("L", SIZE, bytes(pixels)).save(folder / f"{stem}_mask.png")
    wide = b"".join(value.to_bytes(2, "little") for value in objects)
    Image.frombytes("I;16", SIZE, wide).save(folder / f"{stem}_objects.png")
    return path


@pytest.fixture
def shop(tmp_path: Path) -> Path:
    return tmp_path / "out" / "shop"


def test_the_index_lists_every_render_with_what_is_visible(shop: Path) -> None:
    add_masked(shop, 2)
    add_plain(shop, 1)
    add_plain(shop, 10000)
    path, skipped = build_index(shop)
    assert (path, skipped) == (shop / "index.json", [])
    index = json.loads(path.read_text(encoding="utf-8"))
    assert index["project"] == "shop"
    assert index["labels"] == ["chair", "lamp", "table"]
    assert [r["image"] for r in index["renders"]] == ["0001.png", "0002.png", "10000.png"]
    old, masked, _ = index["renders"]
    assert (old["mask"], old["visible_labels"], old["visible_objects"]) == (None, None, None)
    assert masked["mask"] == "0002_mask.png"
    assert masked["camera"] == CAMERA
    assert masked["visible_labels"] == ["chair", "table"]
    assert masked["visible_objects"] == ["chair a", "chair b", "table"]


def test_the_index_is_rebuilt_and_skips_a_render_without_its_image(shop: Path) -> None:
    add_plain(shop, 1)
    add_plain(shop, 2)
    build_index(shop)
    (shop / "0001.png").unlink()
    path, skipped = build_index(shop)
    assert skipped == ["0001.json"]
    assert [r["image"] for r in json.loads(path.read_text())["renders"]] == ["0002.png"]


def test_the_index_keeps_fields_it_does_not_know(shop: Path) -> None:
    add_plain(shop, 1, engine="CYCLES", depth={"unit": "mm"})
    render = json.loads(build_index(shop)[0].read_text())["renders"][0]
    assert (render["engine"], render["depth"]) == ("CYCLES", {"unit": "mm"})


@pytest.mark.parametrize("text", ["{broken", '{"camera": {}}'])
def test_a_json_that_is_not_a_render_is_named_in_the_error(shop: Path, text: str) -> None:
    add_plain(shop, 1)
    (shop / "0002.json").write_text(text)
    with pytest.raises(ValueError, match=r"0002\.json"):
        build_index(shop)


def test_a_project_without_renders_is_an_error(shop: Path) -> None:
    with pytest.raises(ValueError, match="no renders"):
        build_index(shop)
    shop.mkdir(parents=True)
    with pytest.raises(ValueError, match="no renders"):
        build_index(shop)
