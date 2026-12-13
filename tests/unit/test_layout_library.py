import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from syren.config import Settings
from syren.dataset import add_render, default_layout
from syren.layout_library import layout_for, new_layout
from syren.layouts import custom_dir

IMAGE = {"path": "{#}.png", "source": "image"}


def save_custom(name: str, layout: dict[str, Any]) -> None:
    custom_dir().mkdir(parents=True, exist_ok=True)
    (custom_dir() / f"{name}.json").write_text(json.dumps(layout))


@pytest.fixture
def plain(tmp_path: Path) -> Path:
    folder = tmp_path / "out" / "shop"
    folder.mkdir(parents=True)
    Image.new("RGB", (2, 1)).save(folder / "0001.png")
    path = folder / "0001.json"
    path.write_text(json.dumps({"image": "0001.png", "camera": {}}))
    return path


def name_of(target: Path, name: str | None = None, **settings: Any) -> str | None:
    layout = layout_for(target, name, Settings(**settings))[1].layout
    return layout and layout.name


def test_a_dataset_keeps_its_layout_when_the_file_is_edited(plain: Path) -> None:
    target = plain.with_name("chairs")
    for folder, name in (("old", "mine"), ("new", "mine"), ("newer", None)):
        if name is not None:
            entry = IMAGE | {"path": f"{folder}/{{#}}.png"}
            save_custom("mine", {"files": {"image": entry}})
        add_render(plain, target, *layout_for(target, name, Settings()))
    assert [p.name for p in target.iterdir()] == ["old"]
    (custom_dir() / "mine.json").unlink()
    assert name_of(target, "mine") == "mine"


def test_a_dataset_cannot_change_to_another_layout(plain: Path) -> None:
    for name in ("mine", "other"):
        save_custom(name, {"files": {"image": IMAGE}})
    chairs, tables = plain.with_name("chairs"), plain.with_name("tables")
    add_render(plain, chairs, *layout_for(chairs, "mine", Settings()))
    with pytest.raises(ValueError, match="uses the layout mine"):
        name_of(chairs, "other")
    add_render(plain, tables, default_layout)
    with pytest.raises(ValueError, match="without a layout file"):
        name_of(tables, "mine")


def test_a_new_dataset_takes_the_call_then_the_setting_then_the_default(plain: Path) -> None:
    target = plain.with_name("chairs")
    assert name_of(target, "hf_flat", layout="yolo_detect") == "hf_flat"
    assert name_of(target, layout="yolo_detect") == "yolo_detect"
    assert new_layout(Settings())[0] is default_layout


def test_a_setting_does_not_change_a_started_dataset(plain: Path) -> None:
    chairs, tables = plain.with_name("chairs"), plain.with_name("tables")
    add_render(plain, chairs, *layout_for(chairs, "hf_flat", Settings()))
    add_render(plain, tables, default_layout)
    assert name_of(chairs, layout="yolo_detect") == "hf_flat"
    assert name_of(tables, layout="yolo_detect") is None


def test_two_settings_for_the_layout_stop_only_a_new_dataset(plain: Path) -> None:
    both = {"layout": "hf_flat", "layout_script": plain.with_name("mine.py")}
    chairs = plain.with_name("chairs")
    with pytest.raises(ValueError, match="layout and layout_script are both set"):
        name_of(chairs, **both)
    assert name_of(chairs, "yolo_detect", **both) == "yolo_detect"
    add_render(plain, chairs, *layout_for(chairs, "hf_flat", Settings()))
    assert name_of(chairs, **both) == "hf_flat"


def test_an_unknown_layout_names_the_ones_there_are(plain: Path) -> None:
    with pytest.raises(ValueError, match="available: hf_flat, yolo_detect"):
        name_of(plain.with_name("chairs"), "coco")
