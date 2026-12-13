import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from syren.dataset import LayoutError, add_render, default_layout, export, try_layout
from syren.layout_writer import compile_layout, layout_of
from syren.layouts import custom_dir

SIZE = (4, 2)
CHAIR = {"id": 1, "name": "chair a", "label": "chair", "parent_id": None}
TABLE = {"id": 2, "name": "table", "label": "table", "parent_id": None}
IMAGE = {"path": "images/{name}.png", "source": "image"}
CAMERA = {"location_mm": [0, 0, 1], "intrinsics_px": {"fx": 2.5}}


def add_masked(
    folder: Path,
    number: int,
    pixels: tuple[int, ...] = (1, 1, 0, 2, 0, 0, 0, 2),
    labels: tuple[str, str] = ("chair", "table"),
    **extra: Any,
) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{number:04d}"
    Image.new("RGB", SIZE, (number, 0, 0)).save(folder / f"{stem}.png")
    wide = b"".join(value.to_bytes(2, "little") for value in pixels)
    Image.frombytes("I;16", SIZE, wide).save(folder / f"{stem}_objects.png")
    Image.frombytes("L", SIZE, bytes(pixels)).save(folder / f"{stem}_mask.png")
    render = {
        "image": f"{stem}.png",
        "mask": f"{stem}_mask.png",
        "object_mask": f"{stem}_objects.png",
        "camera": CAMERA,
        "labels": {labels[0]: 1, labels[1]: 2},
        "objects": [CHAIR | {"label": labels[0]}, TABLE | {"label": labels[1]}],
    }
    path = folder / f"{stem}.json"
    path.write_text(json.dumps(render | extra))
    return path


@pytest.fixture
def shop(tmp_path: Path) -> Path:
    return tmp_path / "out" / "shop"


def written(target: Path) -> list[str]:
    return sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file())


def save_one(shop: Path, files: dict[str, Any], render: Path | None = None, **layout: Any) -> Path:
    save, rules = compile_layout("test", {"files": files, **layout})
    add_render(render or add_masked(shop, 1), shop / "chairs", save, rules)
    return shop / "chairs"


def body_of(shop: Path, body: Any, render: Path | None = None) -> Any:
    files = {"image": IMAGE, "data": {"path": "data/{name}.json", "body": body}}
    target = save_one(shop, files, render)
    return json.loads((target / "data" / "shop_chairs_img_1.json").read_text(encoding="utf-8"))


def test_fields_put_in_values_and_everything_else_is_kept(shop: Path) -> None:
    body = {
        "project": "$project",
        "dataset": "$dataset",
        "image": ["$number", "$name", "$split", "$width", "$height"],
        "labels": "$labels",
        "camera": ["$camera.location_mm", "$camera.intrinsics_px.fx", "$camera.profile"],
        "target": ["$target", "$target.name"],
        "depth": "$depth_unit_mm",
        "file": "$file.image",
        "price": "$$5",
        "plain": [1, 2.5, True, None, "a $ sign"],
    }
    assert body_of(shop, body) == {
        "project": "shop",
        "dataset": "chairs",
        "image": [1, "shop_chairs_img_1", None, 4, 2],
        "labels": ["chair", "table"],
        "camera": [[0, 0, 1], 2.5, None],
        "target": [None, None],
        "depth": None,
        "file": "../images/shop_chairs_img_1.png",
        "price": "$5",
        "plain": [1, 2.5, True, None, "a $ sign"],
    }


def test_a_row_is_written_for_every_visible_object(shop: Path) -> None:
    row = [f"$object.{key}" for key in ("id", "name", "label", "label_id", "class_index")]
    body = {"$each": "objects", "row": [*row, "$object.parent_id"]}
    only_table = add_masked(shop, 1, pixels=(0, 0, 0, 2, 0, 0, 0, 2))
    assert body_of(shop, body, only_table) == [[2, "table", "table", 2, 1, None]]


def test_boxes_come_from_the_object_mask_and_leave_the_render_alone(shop: Path) -> None:
    row = {key: f"$object.box.{key}" for key in ("xyxy", "xywh", "cxcywh_norm")}
    render = add_masked(shop, 1)
    before = render.read_bytes()
    assert body_of(shop, {"$each": "objects", "row": row}, render) == [
        {"xyxy": [0, 0, 2, 1], "xywh": [0, 0, 2, 1], "cxcywh_norm": [0.25, 0.25, 0.5, 0.5]},
        {"xyxy": [3, 0, 4, 2], "xywh": [3, 0, 1, 2], "cxcywh_norm": [0.875, 0.5, 0.25, 1]},
    ]
    assert render.read_bytes() == before


def test_boxes_in_the_json_do_without_the_masks(shop: Path) -> None:
    objects = [CHAIR | {"box_px": [1, 0, 3, 2]}, TABLE | {"box_px": None}]
    render = add_masked(shop, 1, mask=None, object_mask=None, objects=objects)
    assert body_of(shop, {"$each": "objects", "row": "$object.box.xywh"}, render) == [[1, 0, 2, 2]]


def test_a_full_box_can_be_unknown(shop: Path) -> None:
    objects = [CHAIR | {"full_box_px": [-1.5, 0, 2.5, 1]}, TABLE | {"full_box_px": None}]
    render = add_masked(shop, 1, objects=objects)
    body = {"$each": "objects", "row": "$object.full_box.xywh"}
    assert body_of(shop, body, render) == [[-1.5, 0, 4, 1], None]


def test_labels_are_the_visible_ones_for_an_image(shop: Path) -> None:
    body = {"$each": "labels", "row": ["$label.id", "$label.name", "$label.class_index"]}
    only_table = add_masked(shop, 1, pixels=(0, 0, 0, 2, 0, 0, 0, 2))
    assert body_of(shop, body, only_table) == [[2, "table", 1]]


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("$nmae", "unknown field .*nmae"),
        ("$file.photo", "photo"),
        ("$camera.lenss", "lenss"),
        ("$name.__class__", "unknown field"),
        ("$object.name", "objects loop"),
        ("$label.name", "labels loop"),
        ({"$each": "objects"}, "row"),
        ({"$each": "pixels", "row": 1}, "images, objects or labels"),
        ({"$each": "objects", "row": 1, "if": 2}, "row"),
        ({"$ecah": "objects"}, "ecah"),
        ({"$each": "objects", "row": {"$each": "labels", "row": 1}}, "inside"),
        ({"$each": "objects", "row": {"$each": "images", "row": 1}}, "inside"),
        ({"$each": "images", "row": {"$each": "images", "row": 1}}, "inside"),
    ],
)
def test_a_body_that_makes_no_sense_is_an_error(body: Any, message: str) -> None:
    files = {"image": IMAGE, "data": {"path": "{name}.json", "body": body}}
    with pytest.raises(ValueError, match=message):
        compile_layout("test", {"files": files})


@pytest.mark.parametrize(
    ("path", "body", "message"),
    [
        ("data.json", "$name", "images or objects loop"),
        ("data.json", {"$each": "labels", "row": "$name"}, "images or objects loop"),
        ("{name}.txt", "$name", "has to be a loop"),
        ("data.jsonl", {"a": 1}, "has to be a loop"),
        ("{name}.txt", {"$each": "objects", "row": {"a": 1}}, "row of values"),
        ("{name}.json", "$file.crops", "crops"),
        ("{name}.json", "$file.all", "all"),
    ],
)
def test_a_body_has_to_fit_its_file(path: str, body: Any, message: str) -> None:
    files = {
        "crops": {"path": "{label}/{name}.png", "source": "image"},
        "all": {"path": "all.json", "body": {}},
        "data": {"path": path, "body": body},
    }
    with pytest.raises(ValueError, match=message):
        compile_layout("test", {"files": files})


def test_text_rows_hold_flat_values(shop: Path) -> None:
    row = ["$object.class_index", "$object.box.cxcywh_norm", "$object.parent_id", "a\nb", True]
    files = {"txt": {"path": "{name}.txt", "body": {"$each": "objects", "row": row}}}
    target = save_one(shop, files)
    assert (target / "shop_chairs_img_1.txt").read_bytes() == (
        b"0 0.25 0.25 0.5 0.5 nan a b true\n1 0.875 0.5 0.25 1 nan a b true\n"
    )


def test_small_numbers_are_not_written_with_an_exponent(shop: Path) -> None:
    files = {
        "txt": {"path": "{name}.txt", "body": {"$each": "images", "row": [0.00001, -0.0, 1e20]}}
    }
    text = (save_one(shop, files) / "shop_chairs_img_1.txt").read_text()
    assert text == "0.00001 0 100000000000000000000\n"


def test_an_image_is_converted_only_when_the_type_differs(shop: Path) -> None:
    files = {
        "png": IMAGE,
        "jpg": {"path": "{name}.jpg", "source": "image", "quality": 80},
        "mask": {"path": "{name}_mask.png", "source": "mask"},
        "objects": {"path": "{name}_objects.png", "source": "object_mask"},
        "depth": {"path": "{name}_depth.png", "source": "depth"},
    }
    target = save_one(shop, files)
    assert (target / "images/shop_chairs_img_1.png").read_bytes() == (
        shop / "0001.png"
    ).read_bytes()
    with Image.open(target / "shop_chairs_img_1.jpg") as image:
        assert (image.format, image.size) == ("JPEG", SIZE)
    assert written(target) == [
        "images/shop_chairs_img_1.png",
        "shop_chairs_img_1.jpg",
        "shop_chairs_img_1_mask.png",
        "shop_chairs_img_1_objects.png",
    ]


def test_a_jpeg_render_can_be_saved_as_png(shop: Path) -> None:
    render = add_masked(shop, 1, image="0001.jpg")
    Image.new("RGB", SIZE).save(shop / "0001.jpg")
    target = save_one(shop, {"image": IMAGE}, render)
    with Image.open(target / "images" / "shop_chairs_img_1.png") as image:
        assert (image.format, image.size) == ("PNG", SIZE)


def test_a_file_that_is_not_there_is_null(shop: Path) -> None:
    files = {
        "depth": {"path": "{name}_depth.png", "source": "depth"},
        "data": {"path": "{name}.json", "body": ["$file.depth", "$file.data"]},
    }
    target = save_one(shop, files)
    data = json.loads((target / "shop_chairs_img_1.json").read_text())
    assert data == [None, "shop_chairs_img_1.json"]


def test_a_path_with_the_label_makes_a_file_for_each_visible_label(shop: Path) -> None:
    files = {
        "image": {"path": "{label}/images/{#:03d}.png", "source": "image"},
        "data": {
            "path": "{label}/data.jsonl",
            "body": {
                "$each": "images",
                "row": {
                    "label": "$label.name",
                    "file": "$file.image",
                    "objects": {"$each": "objects", "row": "$object.name"},
                },
            },
        },
    }
    target = save_one(shop, files)
    assert written(target) == [
        "chair/data.jsonl",
        "chair/images/001.png",
        "table/data.jsonl",
        "table/images/001.png",
    ]
    assert json.loads((target / "chair" / "data.jsonl").read_text()) == {
        "label": "chair",
        "file": "images/001.png",
        "objects": ["chair a"],
    }


def test_names_from_the_scene_cannot_leave_the_dataset(shop: Path) -> None:
    files = {"image": {"path": "{label}/{name}.png", "source": "image"}}
    target = save_one(shop, files, add_masked(shop, 1, labels=("../../up", "c:x")))
    assert written(target) == ["_.._up/shop_chairs_img_1.png", "c_x/shop_chairs_img_1.png"]


def test_two_labels_with_one_folder_are_an_error(shop: Path) -> None:
    files = {"image": {"path": "{label}/{name}.png", "source": "image"}}
    with pytest.raises(LayoutError, match=r"a:b.*a\?b|a\?b.*a:b"):
        save_one(shop, files, add_masked(shop, 1, labels=("a:b", "a?b")))
    assert written(shop / "chairs") == []


def test_files_are_never_overwritten(shop: Path) -> None:
    target = shop / "chairs"
    files = {
        "image": IMAGE,
        "other": {"path": "images/{project}_{dataset}_img_{#}.png", "source": "image"},
    }
    with pytest.raises(LayoutError, match="same path"):
        save_one(shop, files)
    assert written(target) == []
    save, rules = compile_layout("test", {"files": {"image": IMAGE}})
    (target / "images").mkdir()
    (target / "images" / "shop_chairs_img_1.png").touch()
    (shop / "chairs.state.json").unlink()
    with pytest.raises(LayoutError, match="already exists"):
        add_render(add_masked(shop, 1), target, save, rules)


def test_an_export_never_replaces_an_image_file_with_a_shared_one(shop: Path) -> None:
    files = {
        "one": {"path": "data{#}.json", "body": "$name"},
        "all": {"path": "{label}.json", "body": {"$each": "images", "row": "$name"}},
    }
    add_masked(shop, 1, labels=("data2", "table"))
    add_masked(shop, 2, labels=("chair", "table"))
    save, rules = compile_layout("test", {"files": files})
    with pytest.raises(LayoutError, match=r"data2\.json"):
        export(shop, "chairs", save, rules)


def test_the_name_of_the_layout_is_used(shop: Path) -> None:
    layout = {"name": "{project}_{split}_{#:05d}", "split": {"val": 1}, "files": {"image": IMAGE}}
    save, rules = compile_layout("test", layout)
    render = add_render(add_masked(shop, 1), shop / "chairs", save, rules)
    assert render.name == "shop_val_00001"
    assert written(shop / "chairs") == ["images/shop_val_00001.png"]


COCO = {
    "info": {"project": "$project"},
    "images": {"$each": "images", "row": {"id": "$number", "file_name": "$file.image"}},
    "annotations": {
        "$each": "objects",
        "row": {"image_id": "$number", "category": "$object.label", "bbox": "$object.box.xywh"},
    },
    "categories": {"$each": "labels", "row": {"id": "$label.id", "name": "$label.name"}},
    "fixed": ["a", {"$each": "images", "row": "$number"}],
}
SHARED = {
    "files": {
        "image": IMAGE,
        "json": {"path": "data.json", "body": COCO},
        "rows": {"path": "rows.jsonl", "body": {"$each": "images", "row": ["$number", "$labels"]}},
        "classes": {"path": "classes.txt", "body": {"$each": "labels", "row": "$label.name"}},
    }
}


def add_three(shop: Path) -> list[Path]:
    return [
        add_masked(shop, 1),
        add_masked(shop, 2, labels=("lamp", "table")),
        add_masked(shop, 3, mask=None, object_mask=None, labels=("a", "b"), objects=[]),
    ]


def test_a_shared_file_is_the_same_after_an_export_and_after_single_renders(shop: Path) -> None:
    paths = add_three(shop)
    for path in paths:
        # each call of the server starts from the files on disk
        save, rules = compile_layout("test", SHARED)
        add_render(path, shop / "single", save, rules)
    save, rules = compile_layout("test", SHARED | {"name": "shop_single_img_{#}"})
    exported, count, _ = export(shop, "exported", save, rules)
    assert count == 3
    assert written(exported) == written(shop / "single")
    for name in ("data.json", "rows.jsonl", "classes.txt"):
        assert (exported / name).read_bytes() == (shop / "single" / name).read_bytes()


def test_lists_in_a_shared_json_grow_and_the_rest_is_replaced(shop: Path) -> None:
    for path in add_three(shop):
        save, rules = compile_layout("test", SHARED)
        add_render(path, shop / "chairs", save, rules)
    data = json.loads((shop / "chairs" / "data.json").read_text())
    assert data["info"] == {"project": "shop"}
    assert [row["id"] for row in data["images"]] == [1, 2, 3]
    assert [(row["image_id"], row["category"]) for row in data["annotations"]] == [
        (1, "chair"),
        (1, "table"),
        (2, "lamp"),
        (2, "table"),
    ]
    assert [row["name"] for row in data["categories"]][:3] == ["chair", "table", "lamp"]
    assert data["fixed"] == ["a", [1, 2, 3]]
    classes = (shop / "chairs" / "classes.txt").read_text().splitlines()
    assert classes == [row["name"] for row in data["categories"]]


@pytest.mark.parametrize(
    ("files", "needs"),
    [
        ({"image": IMAGE}, set()),
        ({"mask": {"path": "{#}.png", "source": "mask"}}, {"mask"}),
        ({"a": {"path": "{#}.png", "source": "depth"}}, {"depth"}),
        ({"a": {"path": "{label}/{#}.png", "source": "image"}}, {"objects"}),
        ({"a": {"path": "{#}.json", "body": "$labels"}}, {"objects"}),
        ({"a": {"path": "{#}.json", "body": ["$depth_unit_mm"]}}, set()),
        ({"a": {"path": "a.json", "body": {"$each": "labels", "row": "$label.id"}}}, set()),
        ({"a": {"path": "{#}.txt", "body": {"$each": "labels", "row": 1}}}, {"objects"}),
        ({"a": {"path": "a.txt", "body": {"$each": "objects", "row": 1}}}, {"objects"}),
        (
            {"a": {"path": "{#}.txt", "body": {"$each": "objects", "row": "$object.box.xyxy"}}},
            {"objects", "box"},
        ),
        (
            {
                "a": {
                    "path": "{#}.txt",
                    "body": {"$each": "objects", "row": "$object.full_box.xywh"},
                }
            },
            {"objects", "full_box"},
        ),
    ],
)
def test_a_layout_knows_what_has_to_be_rendered(files: dict[str, Any], needs: set[str]) -> None:
    assert compile_layout("test", {"files": files})[1].needs == needs


def save_custom(name: str, layout: dict[str, Any]) -> None:
    custom_dir().mkdir(parents=True, exist_ok=True)
    (custom_dir() / f"{name}.json").write_text(json.dumps(layout))


def test_a_dataset_keeps_its_layout_when_the_file_is_edited(shop: Path) -> None:
    target = shop / "chairs"
    save_custom("mine", {"files": {"image": {"path": "old/{#}.png", "source": "image"}}})
    for number, name in enumerate(("mine", "mine", None), 1):
        found = layout_of(target, name)
        assert found is not None
        add_render(add_masked(shop, number), target, *found)
        save_custom("mine", {"files": {"image": {"path": "new/{#}.png", "source": "image"}}})
    assert written(target) == ["old/1.png", "old/2.png", "old/3.png"]
    (custom_dir() / "mine.json").unlink()
    assert layout_of(target, "mine") is not None


def test_a_dataset_cannot_change_to_another_layout(shop: Path) -> None:
    for name in ("mine", "other"):
        save_custom(name, {"files": {"image": IMAGE}})
    assert layout_of(shop / "chairs", None) is None
    found = layout_of(shop / "chairs", "mine")
    assert found is not None
    add_render(add_masked(shop, 1), shop / "chairs", *found)
    with pytest.raises(ValueError, match="uses the layout mine"):
        layout_of(shop / "chairs", "other")
    add_render(add_masked(shop, 1), shop / "plain", default_layout)
    assert layout_of(shop / "plain", None) is None
    with pytest.raises(ValueError, match="without a layout file"):
        layout_of(shop / "plain", "mine")


def test_a_layout_can_be_tried_without_blender() -> None:
    trial = try_layout(*compile_layout("test", SHARED))
    assert trial.files == [
        "classes.txt",
        "data.json",
        *(f"images/sample_dataset_img_{number}.png" for number in (1, 2, 3)),
        "rows.jsonl",
    ]
    assert trial.unsaved == []
