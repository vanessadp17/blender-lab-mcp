import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from syren.config import Settings
from syren.dataset.dataset import add_render, default_layout
from syren.dataset.layout_library import layout_for, list_layouts, new_layout, preview, save_layout
from syren.dataset.layouts import custom_dir

IMAGE = {"path": "{#}.png", "source": "image"}
NAMED = {"path": "{name}.png", "source": "image"}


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


def test_the_list_has_built_in_and_own_layouts_and_names_broken_ones() -> None:
    save_custom("mine", {"extends": "yolo_detect", "description": "Ours"})
    save_custom("broken", {"files": {"image": {"path": "{#}.gif", "source": "image"}}})
    by_name = {entry["name"]: entry for entry in list_layouts()}
    assert list(by_name) == ["broken", "hf_flat", "mine", "yolo_detect"]
    assert by_name["mine"] == {
        "name": "mine",
        "custom": True,
        "description": "Ours",
        "splits": {"train": 0.8, "val": 0.2},
        "renders": ["image", "object_mask"],
    }
    assert by_name["hf_flat"]["custom"] is False
    assert by_name["broken"].keys() == {"name", "custom", "problem"}
    assert "must end in .png" in by_name["broken"]["problem"]


def test_a_preview_shows_the_layout_its_files_and_what_is_rendered() -> None:
    draft = {"extends": "hf_flat", "name": "{#:05d}"}
    shown = preview(draft)
    assert shown["layout"]["name"] == "{#:05d}"
    assert "extends" not in shown["layout"]
    assert shown["renders"] == ["image", "object_mask"]
    assert shown["files"] == ["00001.png", "00002.png", "00003.png", "metadata.jsonl"]
    assert shown["contents"].keys() == {"metadata.jsonl"}
    first = json.loads(shown["contents"]["metadata.jsonl"].splitlines()[0])
    assert first["objects"]["categories"] == ["chair", "table"]
    assert preview("hf_flat")["files"][0] == "metadata.jsonl"


def test_a_preview_renders_only_what_the_files_need() -> None:
    files = {
        "image": IMAGE,
        "depth": {"path": "d/{#}.png", "source": "depth"},
        "normals": {"path": "n/{#}.png", "source": "normals"},
    }
    assert preview({"files": {"image": IMAGE}})["renders"] == ["image"]
    assert preview({"files": files})["renders"] == ["image", "depth", "normals"]


def test_a_saved_layout_is_kept_as_it_was_given() -> None:
    draft = {"extends": "yolo_detect", "split": {"train": 0.7, "val": 0.3}}
    path = save_layout("mine", draft)
    assert path == custom_dir() / "mine.json"
    assert json.loads(path.read_text(encoding="utf-8")) == draft


def test_a_layout_is_replaced_only_when_asked(plain: Path) -> None:
    first, second = ({"files": {"image": IMAGE | {"path": f"{x}/{{#}}.png"}}} for x in "ab")
    path = save_layout("mine", first)
    with pytest.raises(ValueError, match="mine already exists"):
        save_layout("mine", second)
    assert json.loads(path.read_text(encoding="utf-8")) == first
    save_layout("mine", second, replace=True)
    assert json.loads(path.read_text(encoding="utf-8")) == second


@pytest.mark.parametrize(
    ("name", "draft", "message"),
    [
        ("../mine", {"files": {"image": IMAGE}}, "lowercase letters"),
        ("hf_flat", {"files": {"image": IMAGE}}, "built in"),
        ("mine", {"files": {}}, "files"),
        ("mine", {"extends": "mine"}, "extend each other"),
        ("mine", {"files": {"a": {"path": "a.json", "body": "$labls"}}}, "unknown field"),
        ("mine", {"name": "{#}", "files": {"a": IMAGE, "b": NAMED}}, "have the same path"),
    ],
)
def test_a_layout_that_does_not_work_is_not_saved(
    name: str, draft: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        save_layout(name, draft, replace=True)
    assert not custom_dir().exists()


def test_an_own_layout_with_the_name_of_a_later_built_in_one_can_be_replaced() -> None:
    save_custom("hf_flat", {"files": {"image": IMAGE}})
    draft = {"files": {"image": IMAGE | {"path": "x/{#}.png"}}}
    assert json.loads(save_layout("hf_flat", draft, replace=True).read_text()) == draft
