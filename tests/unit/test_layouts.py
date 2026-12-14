import json
from pathlib import Path
from typing import Any

import pytest

from syren.dataset import layouts
from syren.dataset.layouts import LayoutFile, custom_dir, fill, load, merge, resolve, safe_name

IMAGE = {"path": "images/{name}.png", "source": "image"}


def layout(**changes: Any) -> LayoutFile:
    return LayoutFile.model_validate({"files": {"image": IMAGE}, **changes})


def with_file(**entry: Any) -> LayoutFile:
    return layout(files={"image": IMAGE, "other": entry})


def save_custom(name: str, value: object) -> None:
    custom_dir().mkdir(parents=True, exist_ok=True)
    (custom_dir() / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")


def test_a_template_is_filled_with_names_and_a_padded_number() -> None:
    values = {"project": "shop", "split": "val"}
    assert fill("{split}/{project}_{#:05d}_{#}.png", values, 42) == "val/shop_00042_42.png"


@pytest.mark.parametrize(
    "path",
    [
        "{name.__class__}.png",
        "{#:099999999d}.png",
        "{#!r}.png",
        "{0}.png",
        "{}.png",
        "{{name}}.png",
        "{{name}#}.png",
        "{other}/{#}.png",
        "{#}.png}",
    ],
)
def test_only_known_placeholders_are_allowed(path: str) -> None:
    with pytest.raises(ValueError, match="placeholder"):
        with_file(path=path, source="image")


@pytest.mark.parametrize(
    "path",
    [
        "../{#}.png",
        "a/../../{#}.png",
        "/{#}.png",
        "C:/{#}.png",
        "a\\{#}.png",
        "./{#}.png",
        "a//{#}.png",
        "a./{#}.png",
        "a /{#}.png",
        "nul/{#}.png",
        "com{#}.png",
        "a\n/{#}.png",
        "{#}.png:hidden.png",
    ],
)
def test_a_path_that_leaves_the_dataset_or_windows_refuses_is_an_error(path: str) -> None:
    with pytest.raises(ValueError, match="path"):
        with_file(path=path, source="image")


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ({"path": "{#}.png"}, "either a source or a body"),
        ({"path": "{#}.png", "source": "image", "body": 1}, "either a source or a body"),
        ({"path": "{#}.gif", "source": "image"}, "png"),
        ({"path": "{#}.json", "source": "image"}, "png"),
        ({"path": "{#}.png", "body": {}}, "json"),
        ({"path": "{#}", "body": {}}, "json"),
        ({"path": "{#}.jpg", "source": "mask"}, "only be png"),
        ({"path": "{#}.jpeg", "source": "depth"}, "only be png"),
        ({"path": "image.png", "source": "image"}, "one file per image"),
        ({"path": "{label}.png", "source": "image"}, "one file per image"),
        ({"path": "{#}.png", "source": "image", "quality": 90}, "quality"),
        ({"path": "{#}.jpg", "source": "image", "quality": 101}, "100"),
        ({"path": "{#}.jpg", "source": "video"}, "depth"),
        ({"path": "{#}.jpg", "source": "image", "size": 5}, "size"),
        ({"path": "{split}/{#}.png", "source": "image"}, "split"),
    ],
)
def test_a_file_that_makes_no_sense_is_an_error(entry: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        with_file(**entry)


def test_two_files_with_one_path_are_an_error() -> None:
    with pytest.raises(ValueError, match="same path"):
        with_file(path="Images/{name}.png", source="mask")


@pytest.mark.parametrize("name", ["{project}", "a/{#}", "{name}_{#}", "{label}{#}", "{split}{#}"])
def test_a_name_needs_the_number_and_no_folder(name: str) -> None:
    with pytest.raises(ValueError, match="name"):
        layout(name=name)


@pytest.mark.parametrize(
    "split",
    [
        {},
        {"train": 0.8},
        {"train": 0.8, "val": 0.2, "test": 0.1},
        {"train": 1.2, "val": -0.2},
        {"train": 1, "val": 0},
        {"../train": 0.5, "val": 0.5},
        {"Train": 0.5, "train": 0.5},
    ],
)
def test_split_ratios_add_up_to_one(split: dict[str, float]) -> None:
    with pytest.raises(ValueError, match="split"):
        layout(split=split)


def test_three_splits_with_rounding_are_fine() -> None:
    assert layout(split={"train": 0.7, "val": 0.2, "test": 0.1}).split is not None


def test_a_layout_needs_files_and_no_unknown_keys() -> None:
    with pytest.raises(ValueError, match="files"):
        LayoutFile.model_validate({"files": {}})
    with pytest.raises(ValueError, match="spilt"):
        layout(spilt={"train": 1})
    with pytest.raises(ValueError, match="files"):
        layout(files={"my file": IMAGE})


@pytest.mark.parametrize(
    ("value", "safe"),
    [
        ("chair", "chair"),
        ("a/b\\c:d", "a_b_c_d"),
        ("..", "_"),
        ("con", "_con"),
        ("x. ", "x"),
        ("caf\U000000e9", "caf\U000000e9"),
    ],
)
def test_unsafe_names_are_replaced(value: str, safe: str) -> None:
    assert safe_name(value) == safe


def test_a_merge_changes_keys_and_null_removes_them() -> None:
    base = {"name": "a", "split": {"train": 1}, "files": {"image": {"path": "a"}, "data": {}}}
    patch = {"split": None, "files": {"image": {"path": "b"}, "data": None, "new": {"path": "c"}}}
    assert merge(base, patch) == {
        "name": "a",
        "files": {"image": {"path": "b"}, "new": {"path": "c"}},
    }
    assert base["split"] == {"train": 1}


def test_a_layout_extends_another_by_name() -> None:
    save_custom("plain", {"name": "{#}", "files": {"image": IMAGE}})
    save_custom("renamed", {"extends": "plain", "name": "{project}_{#}"})
    assert load("renamed") == {"name": "{project}_{#}", "files": {"image": IMAGE}}
    draft = resolve({"extends": "renamed", "files": {"image": {"path": "{#}.png"}}})
    assert draft["files"]["image"] == {"path": "{#}.png", "source": "image"}


def test_layouts_that_extend_each_other_are_an_error() -> None:
    save_custom("a", {"extends": "b"})
    save_custom("b", {"extends": "a"})
    with pytest.raises(ValueError, match="a -> b -> a"):
        load("a")


@pytest.mark.parametrize("name", ["gone", "../config", ""])
def test_an_unknown_layout_lists_the_known_ones(name: str) -> None:
    save_custom("mine", {})
    with pytest.raises(ValueError, match=r"available: .*mine"):
        load(name)


@pytest.mark.parametrize("value", [["a list"], {"extends": 5}])
def test_a_file_that_is_not_a_layout_is_an_error(value: object) -> None:
    save_custom("broken", value)
    with pytest.raises(ValueError, match="layout"):
        load("broken")


def test_a_broken_file_is_named_in_the_error() -> None:
    save_custom("broken", {})
    (custom_dir() / "broken.json").write_text("{")
    with pytest.raises(ValueError, match=r"broken\.json"):
        load("broken")


def test_the_layout_of_the_user_wins_over_a_built_in_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(layouts, "BUILTIN_DIR", tmp_path)
    (tmp_path / "flat.json").write_text('{"name": "theirs"}')
    assert load("flat") == {"name": "theirs"}
    save_custom("flat", {"name": "mine"})
    assert load("flat") == {"name": "mine"}
