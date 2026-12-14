import json
from pathlib import Path

import pytest
from PIL import Image

from syren.dataset.dataset import _write_samples as write_samples
from syren.dataset.dataset import add_render, try_layout
from syren.dataset.layout_writer import compile_layout
from syren.dataset.layouts import BUILTIN_DIR, load, resolve


def build(tmp_path: Path, name: str) -> Path:
    folder = tmp_path / "shop"
    save, rules = compile_layout(name, load(name))
    for path in write_samples(folder):
        add_render(path, folder / "chairs", save, rules)
    return folder / "chairs"


def written(target: Path) -> list[str]:
    return sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file())


def test_every_built_in_layout_can_be_used_and_says_what_it_is() -> None:
    names = [path.stem for path in BUILTIN_DIR.glob("*.json")]
    assert sorted(names) == ["hf_flat", "yolo_detect"]
    for name in names:
        assert load(name)["description"]
        assert try_layout(*compile_layout(name, load(name))).files


def test_hf_flat_writes_images_beside_their_metadata(tmp_path: Path) -> None:
    target = build(tmp_path, "hf_flat")
    images = [f"shop_chairs_img_{number}.png" for number in (1, 2, 3)]
    assert written(target) == ["metadata.jsonl", *images]
    rows = [json.loads(line) for line in (target / "metadata.jsonl").read_text().splitlines()]
    boxes = [[1, 0, 1, 1], [2, 0, 1, 1]]
    assert rows == [
        {"file_name": images[0], "objects": {"bbox": boxes, "categories": ["chair", "table"]}},
        {"file_name": images[1], "objects": {"bbox": boxes, "categories": ["chair", "lamp"]}},
        {"file_name": images[2], "objects": {"bbox": [], "categories": []}},
    ]


def test_yolo_detect_writes_a_label_file_for_every_image(tmp_path: Path) -> None:
    target = build(tmp_path, "yolo_detect")
    stems = ["train/shop_chairs_img_1", "train/shop_chairs_img_2", "val/shop_chairs_img_3"]
    assert written(target) == [
        "data.yaml",
        *(f"images/{stem}.jpg" for stem in stems),
        *(f"labels/{stem}.txt" for stem in stems),
    ]
    with Image.open(target / f"images/{stems[0]}.jpg") as image:
        assert image.format == "JPEG"
    texts = [(target / f"labels/{stem}.txt").read_text() for stem in stems]
    assert texts == [
        "0 0.5 0.5 0.333333 1\n1 0.833333 0.5 0.333333 1\n",
        "0 0.5 0.5 0.333333 1\n2 0.833333 0.5 0.333333 1\n",
        "",
    ]
    assert json.loads((target / "data.yaml").read_text()) == {
        "train": "images/train",
        "val": "images/val",
        "names": ["chair", "table", "lamp"],
    }


@pytest.mark.parametrize("name", ["hf_flat", "yolo_detect"])
def test_built_in_layouts_need_boxes_but_no_mask_files(name: str) -> None:
    assert compile_layout(name, load(name))[1].needs == {"objects", "box"}


def test_the_example_of_the_decision_works(tmp_path: Path) -> None:
    draft = resolve({"extends": "yolo_detect", "name": "{project}_{#:05d}"})
    assert "labels/val/sample_00003.txt" in try_layout(*compile_layout("draft", draft)).files
