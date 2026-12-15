import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from syren.dataset.dataset import (
    Render,
    add_render,
    default_layout,
    export,
    try_layout,
)
from syren.dataset.state import Rules, StoredLayout, choose_split, load_state

CHAIR = {"id": 1, "name": "chair", "label": "chair", "parent_id": None}


def add_plain(folder: Path, number: int, **extra: Any) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (2, 1)).save(folder / f"{number:04d}.png")
    path = folder / f"{number:04d}.json"
    path.write_text(json.dumps({"image": f"{number:04d}.png", "camera": {}, **extra}))
    return path


@pytest.fixture
def shop(tmp_path: Path) -> Path:
    return tmp_path / "out" / "shop"


def nothing(_render: Render, _out: Path) -> None: ...


def splits_of(count: int, target: Path, rules: Rules) -> list[str | None]:
    plain = add_plain(target.parent, 1)
    return [add_render(plain, target, nothing, rules).split for _ in range(count)]


def test_images_go_to_the_split_furthest_below_its_ratio(shop: Path) -> None:
    seen = splits_of(10, shop / "chairs", Rules(splits={"train": 0.8, "val": 0.2}))
    assert seen[:3] == ["train", "train", "val"]
    assert (seen.count("train"), seen.count("val")) == (8, 2)
    state = load_state(shop / "chairs")
    assert state is not None
    assert state.splits == {"train": 8, "val": 2}


def test_three_splits_keep_their_ratios(shop: Path) -> None:
    seen = splits_of(20, shop / "chairs", Rules(splits={"train": 0.7, "val": 0.2, "test": 0.1}))
    assert [seen.count(name) for name in ("train", "val", "test")] == [14, 4, 2]


def test_a_split_chosen_by_hand_counts_like_any_other(shop: Path) -> None:
    rules = Rules(splits={"train": 0.5, "val": 0.5})
    plain, target = add_plain(shop, 1), shop / "chairs"
    assert add_render(plain, target, nothing, rules, split="val").split == "val"
    later = [add_render(plain, target, nothing, rules).split for _ in range(2)]
    assert later == ["train", "train"]


@pytest.mark.parametrize(
    ("splits", "message"), [({}, "no splits"), ({"train": 0.5, "val": 0.5}, "train, val")]
)
def test_an_unknown_split_is_an_error_and_adds_nothing(
    shop: Path, splits: dict[str, float], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        add_render(add_plain(shop, 1), shop / "chairs", nothing, Rules(splits=splits), split="test")
    assert not (shop / "chairs").exists()


def test_a_group_of_images_gets_one_split(shop: Path) -> None:
    rules, target = Rules(splits={"train": 0.8, "val": 0.2}), shop / "chairs"
    chosen: list[str | None] = []
    for _ in range(5):
        chosen.append(choose_split(target, rules, 4))
        for number in range(1, 5):
            add_render(add_plain(shop, number), target, nothing, rules, chosen[-1])
    assert chosen == ["train", "train", "val", "train", "train"]
    state = load_state(target)
    assert state is not None
    assert state.splits == {"train": 16, "val": 4}


def test_one_image_at_a_time_a_group_gets_the_split_it_would_have_had(shop: Path) -> None:
    rules, target = Rules(splits={"train": 0.8, "val": 0.2}), shop / "chairs"
    for number in range(1, 11):
        expected = choose_split(target, rules)
        assert add_render(add_plain(shop, number), target, nothing, rules).split == expected


def test_without_splits_a_group_has_none(shop: Path) -> None:
    assert choose_split(shop / "chairs", Rules(), 4) is None


def test_without_rules_there_is_no_split(shop: Path) -> None:
    assert splits_of(1, shop / "chairs", Rules()) == [None]


def test_rules_can_name_the_images(shop: Path) -> None:
    rules = Rules(
        splits={"val": 1},
        name=lambda project, dataset, number, split: f"{project}-{dataset}-{split}-{number}",
    )
    render = add_render(add_plain(shop, 1), shop / "chairs", nothing, rules)
    assert render.name == "shop-chairs-val-1"


def test_a_dataset_never_mixes_two_layouts(shop: Path) -> None:
    plain, target = add_plain(shop, 1), shop / "chairs"
    mine = Rules(layout=StoredLayout(name="mine", layout={"files": {}}))
    add_render(plain, target, nothing, mine)
    add_render(plain, target, nothing, mine)
    with pytest.raises(ValueError, match="another layout"):
        add_render(plain, target, default_layout)
    state = load_state(target)
    assert state is not None
    assert (state.layout, state.next_number) == (mine.layout, 3)


def test_a_state_file_from_an_older_version_still_loads(shop: Path) -> None:
    (shop / "chairs").mkdir(parents=True)
    (shop / "chairs.state.json").write_text('{"next_number": 5, "labels": {"chair": 1}}')
    assert add_render(add_plain(shop, 1), shop / "chairs", nothing).number == 5


def test_a_dataset_that_does_not_exist_has_no_state(shop: Path) -> None:
    assert load_state(shop / "chairs") is None


def test_shared_files_are_finished_after_each_render_but_once_for_an_export(shop: Path) -> None:
    calls: list[str] = []
    rules = Rules(finish=lambda: calls.append("finish"))

    def save(_render: Render, _out: Path) -> None:
        calls.append("save")

    plain = add_plain(shop, 1)
    add_plain(shop, 2)
    add_render(plain, shop / "chairs", save, rules)
    add_render(plain, shop / "chairs", save, rules)
    assert calls == ["save", "finish"] * 2
    calls.clear()
    export(shop, "tables", save, rules)
    assert calls == ["save", "save", "finish"]


def test_an_export_that_cannot_be_finished_leaves_nothing_behind(shop: Path) -> None:
    def fail() -> None:
        raise OSError("disk full")

    add_plain(shop, 1)
    before = sorted(shop.iterdir())
    with pytest.raises(OSError, match="disk full"):
        export(shop, "chairs", nothing, Rules(finish=fail))
    assert sorted(shop.iterdir()) == before


BOXED = CHAIR | {"box_px": [0, 0, 1, 1]}


@pytest.mark.parametrize(
    ("needs", "render", "lacks"),
    [
        ("depth", {}, "depth"),
        ("normals", {}, "normals"),
        ("box", {"objects": [CHAIR]}, "masks"),
        ("objects", {"objects": [CHAIR]}, "masks"),
        ("mask", {"objects": [BOXED]}, "masks"),
        ("object_mask", {"objects": [BOXED]}, "masks"),
        ("full_box", {"objects": [BOXED]}, "full boxes"),
    ],
)
def test_an_export_names_the_renders_that_lack_something(
    shop: Path, needs: str, render: dict[str, Any], lacks: str
) -> None:
    for number in (1, 2):
        add_plain(shop, number, labels={"chair": 1}, **render)
    with pytest.raises(ValueError, match=rf"0001\.json \({lacks}\), 0002\.json \({lacks}\)"):
        export(shop, "chairs", nothing, Rules(needs=frozenset({needs})))
    assert not (shop / "chairs").exists()


@pytest.mark.parametrize("needs", ["box", "objects"])
def test_boxes_in_the_json_do_for_a_layout_without_mask_files(shop: Path, needs: str) -> None:
    add_plain(shop, 1, labels={"chair": 1}, objects=[BOXED])
    assert export(shop, "chairs", nothing, Rules(needs=frozenset({needs})))[1] == 1


def test_a_scene_without_labels_lacks_no_masks(shop: Path) -> None:
    add_plain(shop, 1)
    needs = frozenset({"mask", "object_mask", "objects", "box", "full_box"})
    assert export(shop, "chairs", nothing, Rules(needs=needs))[1] == 1


def test_trying_a_layout_follows_its_rules() -> None:
    trial = try_layout(default_layout, Rules(splits={"train": 1}))
    assert trial.sample.split == "train"
