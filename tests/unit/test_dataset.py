import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from syren.dataset.dataset import (
    LayoutError,
    Render,
    add_label_mask,
    add_render,
    add_visible_boxes,
    default_layout,
    export,
    load_layout_script,
    remove_object_mask,
    try_layout,
)
from syren.dataset.index import build_index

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


def test_the_index_skips_a_render_that_is_still_running(shop: Path) -> None:
    add_plain(shop, 1)
    (shop / "0002.json").write_bytes(b"")
    path, skipped = build_index(shop)
    assert skipped == ["0002.json"]
    assert [r["image"] for r in json.loads(path.read_text())["renders"]] == ["0001.png"]


def test_export_skips_a_render_that_is_still_running(shop: Path) -> None:
    add_masked(shop, 1)
    (shop / "0002.json").write_bytes(b"")
    _, count, skipped = export(shop, "chairs", default_layout)
    assert (count, skipped) == (1, ["0002.json"])


def test_the_index_keeps_fields_it_does_not_know(shop: Path) -> None:
    add_plain(shop, 1, engine="CYCLES", weather={"sun": "low"})
    render = json.loads(build_index(shop)[0].read_text())["renders"][0]
    assert (render["engine"], render["weather"]) == ("CYCLES", {"sun": "low"})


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


def rows(target: Path) -> list[dict[str, Any]]:
    text = (target / "metadata.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def pixels(path: Path) -> list[int]:
    with Image.open(path) as image:
        return list(image.tobytes())


def script(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "my_layout.py"
    path.write_text(body)
    return path


def test_a_render_tells_a_layout_everything_about_one_image(shop: Path) -> None:
    seen: list[Render] = []
    masks: list[list[int]] = []

    def save(render: Render, out: Path) -> None:
        assert out == shop / "chairs"
        assert out.is_dir()
        seen.append(render)
        assert render.mask is not None
        masks.append(pixels(render.mask))

    render = add_render(add_masked(shop, 7), shop / "chairs", save)
    assert seen == [render]
    assert (render.project, render.dataset, render.number) == ("shop", "chairs", 1)
    assert render.name == "shop_chairs_img_1"
    assert render.image == shop / "0007.png"
    assert render.object_mask == shop / "0007_objects.png"
    assert render.labels == {"chair": 1, "table": 3}
    assert [o["name"] for o in render.objects or []] == ["chair a", "chair b", "table"]
    assert (render.camera, render.target) == (CAMERA, None)
    assert render.all_labels == SCENE
    assert masks == [[0, 0, 1, 1, 3, 3, 1, 0]]


def test_the_project_is_not_repeated_in_the_name(shop: Path) -> None:
    render = add_render(add_plain(shop, 1), shop / "shop_dataset", default_layout)
    assert render.name == "shop_dataset_img_1"


def test_label_ids_never_change_when_a_label_is_added(shop: Path) -> None:
    target = shop / "chairs"
    add_render(add_masked(shop, 1, {"chair": 1, "table": 3}), target, default_layout)
    later = add_masked(shop, 2, {"bin": 1, "chair": 2, "table": 3}, (0, 1, 2, 3, 0, 0, 0, 0))
    render = add_render(later, target, default_layout)
    assert render.number == 2
    assert render.all_labels == {"chair": 1, "table": 2, "bin": 3}
    assert pixels(target / "masks" / "shop_chairs_img_1.png") == [0, 0, 1, 1, 2, 2, 1, 0]
    assert pixels(target / "masks" / "shop_chairs_img_2.png") == [0, 3, 1, 2, 0, 0, 0, 0]
    assert json.loads((target / "labels.json").read_text()) == render.all_labels


def test_the_default_layout_writes_a_row_for_each_image(shop: Path) -> None:
    target = shop / "chairs"
    add_render(add_masked(shop, 1), target, default_layout)
    add_render(add_plain(shop, 2), target, default_layout)
    first, second = rows(target)
    assert first["file_name"] == "images/shop_chairs_img_1.png"
    assert first["mask_file_name"] == "masks/shop_chairs_img_1.png"
    assert first["object_mask_file_name"] == "object_masks/shop_chairs_img_1.png"
    assert first["labels"] == ["chair", "table"]
    assert first["objects"] == OBJECTS[:3]
    assert first["camera"] == CAMERA
    for key in ("file_name", "mask_file_name", "object_mask_file_name"):
        assert (target / first[key]).is_file()
    assert (target / second["file_name"]).read_bytes() == (shop / "0002.png").read_bytes()
    assert [second[k] for k in ("mask_file_name", "object_mask_file_name", "labels")] == [None] * 3


def test_a_dataset_that_was_deleted_starts_again(shop: Path) -> None:
    target = shop / "chairs"
    add_render(add_masked(shop, 1), target, default_layout)
    assert (shop / "chairs.state.json").is_file()
    shutil.rmtree(target)
    render = add_render(add_masked(shop, 2, {"zebra": 1}), target, default_layout)
    assert (render.number, render.all_labels) == (1, {"zebra": 1})


def test_a_dataset_holds_at_most_255_labels(shop: Path) -> None:
    labels = {f"label {number}": number for number in range(1, 256)}
    add_render(add_masked(shop, 1, labels), shop / "chairs", default_layout)
    with pytest.raises(ValueError, match="255 labels"):
        add_render(add_masked(shop, 2, {"one more": 1}), shop / "chairs", default_layout)


def test_a_script_replaces_the_default_layout(
    shop: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    save = load_layout_script(
        script(
            tmp_path,
            "import shutil\nprint('loading')\n"
            "def save(r, folder):\n"
            "    print('saving')\n"
            "    shutil.copy(r.image, folder / f'{r.number}.png')\n",
        )
    )
    add_render(add_masked(shop, 1), shop / "chairs", save)
    assert [p.name for p in (shop / "chairs").iterdir()] == ["1.png"]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.split() == ["loading", "saving"]


def test_a_failing_script_shows_its_line_and_uses_up_the_number(shop: Path, tmp_path: Path) -> None:
    save = load_layout_script(script(tmp_path, "def save(render, out):\n    render.lables\n"))
    with pytest.raises(LayoutError, match=r"(?s)my_layout\.py.*line 2.*lables"):
        add_render(add_masked(shop, 1), shop / "chairs", save)
    assert add_render(add_masked(shop, 2), shop / "chairs", default_layout).number == 2


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("x = 1", "no function called save"),
        ("save = 1", "no function"),
        ("def save(", "never closed"),
        ("raise SystemExit", "SystemExit"),
    ],
)
def test_a_script_that_cannot_be_used_is_an_error(tmp_path: Path, body: str, message: str) -> None:
    with pytest.raises(LayoutError, match=message):
        load_layout_script(script(tmp_path, body))


def test_a_missing_script_is_named_in_the_error(tmp_path: Path) -> None:
    with pytest.raises(LayoutError, match="gone"):
        load_layout_script(tmp_path / "gone.py")


def test_a_script_cannot_stop_the_server(shop: Path, tmp_path: Path) -> None:
    save = load_layout_script(script(tmp_path, "def save(render, out):\n    raise SystemExit\n"))
    with pytest.raises(LayoutError, match="SystemExit"):
        add_render(add_masked(shop, 1), shop / "chairs", save)


def test_export_saves_every_plain_render_in_order(shop: Path) -> None:
    add_masked(shop, 10)
    add_masked(shop, 9)
    add_plain(shop, 3)
    (shop / "0003.png").unlink()
    target, count, skipped = export(shop, "chairs", default_layout)
    assert (target, count, skipped) == (shop / "chairs", 2, ["0003.json"])
    assert [r["file_name"] for r in rows(target)] == [
        "images/shop_chairs_img_1.png",
        "images/shop_chairs_img_2.png",
    ]
    assert (target / "images" / "shop_chairs_img_1.png").read_bytes() == (
        shop / "0009.png"
    ).read_bytes()
    assert (shop / "0009.png").is_file()


def test_a_taken_dataset_name_gets_a_number(shop: Path) -> None:
    add_plain(shop, 1)
    names = [export(shop, "chairs", default_layout)[0].name for _ in range(3)]
    assert names == ["chairs", "chairs_1", "chairs_2"]
    assert rows(shop / "chairs_1")[0]["file_name"] == "images/shop_chairs_1_img_1.png"
    assert [len(rows(shop / name)) for name in names] == [1, 1, 1]


def test_a_failed_export_leaves_nothing_behind(shop: Path, tmp_path: Path) -> None:
    add_plain(shop, 1)
    add_plain(shop, 2)
    body = "def save(r, out):\n    (out / str(r.number)).touch()\n    assert r.number < 2\n"
    before = sorted(shop.iterdir())
    with pytest.raises(LayoutError, match="AssertionError"):
        export(shop, "chairs", load_layout_script(script(tmp_path, body)))
    assert sorted(shop.iterdir()) == before


def test_export_refuses_a_bad_name_or_an_empty_project(shop: Path) -> None:
    with pytest.raises(ValueError, match="dataset name"):
        export(shop, "../chairs", default_layout)
    with pytest.raises(ValueError, match="no renders"):
        export(shop, "chairs", default_layout)
    assert not shop.exists()


def test_trying_a_layout_shows_the_render_and_the_files(tmp_path: Path) -> None:
    report = try_layout(default_layout)
    assert "metadata.jsonl" in report.contents
    assert report.sample.depth_unit_mm == 0.5
    assert all("full_box_px" in o and "box_px" in o for o in report.sample.objects or [])
    assert "depth/sample_dataset_img_1.png" in report.files
    assert "normals/sample_dataset_img_1.png" in report.files
    assert "depth/sample_dataset_img_2.png" not in report.files
    assert report.sample.name == "sample_dataset_img_1"
    assert report.sample.labels == {"chair": 1, "table": 2}
    assert "images/sample_dataset_img_1.png" in report.files
    assert "metadata.jsonl" in report.files
    assert report.unsaved == []
    assert not report.sample.image.exists()


def test_trying_a_layout_names_the_images_it_did_not_save(tmp_path: Path) -> None:
    body = (
        "import shutil\n"
        "def save(render, out):\n"
        "    for label in render.labels or {}:\n"
        "        shutil.copy(render.image, out / f'{label}_{render.number}.png')\n"
    )
    report = try_layout(load_layout_script(script(tmp_path, body)))
    assert report.files == ["chair_1.png", "chair_2.png", "lamp_2.png", "table_1.png"]
    assert report.unsaved == ["sample_dataset_img_3"]


def test_the_script_in_the_readme_groups_renders_by_label(tmp_path: Path) -> None:
    readme = (Path(__file__).parents[2] / "README.md").read_text(encoding="utf-8")
    body = next(b for b in readme.split("```python\n")[1:] if "def save" in b).split("```")[0]
    report = try_layout(load_layout_script(script(tmp_path, body)))
    for label in ("chair", "lamp", "table"):
        assert f"{label}/metadata.json" in report.files
    assert "chair/masks/objects/sample_dataset_img_2_objects.png" in report.files
    assert "table/images/sample_dataset_img_2.png" not in report.files


def test_the_label_mask_is_made_from_the_object_mask(shop: Path) -> None:
    ids = {"chair": 1, "lamp": 254, "table": 255}
    objects = [*OBJECTS[:2], {**OBJECTS[2], "id": 32767}, OBJECTS[3]]
    path = add_plain(
        shop, 1, mask=None, object_mask="0001_objects.png", labels=ids, objects=objects
    )
    wide = b"".join(n.to_bytes(2, "little") for n in (0, 1, 2, 32767, 4, 4, 0, 1))
    Image.frombytes("I;16", SIZE, wide).save(shop / "0001_objects.png")
    made = shop / "0001_mask.png"
    assert add_label_mask(path) == made
    with Image.open(made) as image:
        assert (image.mode, image.size) == ("L", SIZE)
    assert pixels(made) == [0, 1, 1, 255, 254, 254, 0, 1]
    assert json.loads(path.read_text())["mask"] == "0001_mask.png"


def test_a_render_without_an_object_mask_gets_no_label_mask(shop: Path) -> None:
    path = add_plain(shop, 1, mask=None, object_mask=None, labels={}, objects=[])
    assert add_label_mask(path) is None
    assert json.loads(path.read_text())["mask"] is None
    assert not (shop / "0001_mask.png").exists()


def test_visible_boxes_go_around_the_pixels_of_each_object(shop: Path) -> None:
    path = add_masked(shop, 1, objects=(0, 1, 1, 0, 300, 0, 1, 2))
    add_visible_boxes(path)
    boxes = {o["name"]: o["box_px"] for o in json.loads(path.read_text())["objects"]}
    assert boxes == {
        "chair a": [1, 0, 3, 2],
        "chair b": [3, 1, 4, 2],
        "table": [0, 1, 1, 2],
        "lamp": None,
    }
    render = add_render(path, shop / "chairs", default_layout)
    assert [o["box_px"] for o in render.objects or []] == [[1, 0, 3, 2], [3, 1, 4, 2], [0, 1, 1, 2]]


def test_a_render_without_masks_has_no_boxes_to_add(shop: Path) -> None:
    path = add_plain(shop, 1, object_mask=None, objects=[])
    add_visible_boxes(path)
    assert json.loads(path.read_text())["objects"] == []


def test_removing_the_object_mask_keeps_the_boxes_read_from_it(shop: Path) -> None:
    path = add_masked(shop, 1)
    add_visible_boxes(path)
    boxed = json.loads(path.read_text())
    remove_object_mask(path)
    assert json.loads(path.read_text()) == boxed | {"object_mask": None}
    assert not (shop / "0001_objects.png").exists()


def visible(path: Path) -> tuple[list[str] | None, list[str] | None]:
    render = add_render(path, path.parent / "chairs", default_layout)
    labels = None if render.labels is None else list(render.labels)
    return labels, None if render.objects is None else [o["name"] for o in render.objects]


def test_without_a_label_mask_the_labels_are_those_of_the_visible_objects(shop: Path) -> None:
    path = add_masked(shop, 1)
    path.write_text(json.dumps(json.loads(path.read_text()) | {"mask": None}))
    assert visible(path) == (["chair", "table"], ["chair a", "chair b", "table"])


def test_without_masks_an_object_with_a_visible_box_is_visible(shop: Path) -> None:
    boxes = ([0, 0, 1, 1], None, [1, 0, 2, 1], None)
    objects = [entry | {"box_px": box} for entry, box in zip(OBJECTS, boxes, strict=True)]
    path = add_plain(shop, 1, labels=SCENE, objects=objects)
    assert visible(path) == (["chair", "table"], ["chair a", "table"])


def test_without_masks_or_boxes_nothing_is_known_to_be_visible(shop: Path) -> None:
    assert visible(add_plain(shop, 1, labels=SCENE, objects=OBJECTS)) == (None, None)


def add_with_depth(folder: Path, number: int) -> Path:
    names = {kind: f"{number:04d}_{kind}.png" for kind in ("depth", "normals")}
    path = add_plain(folder, number, depth_unit_mm=0.5, **names)
    Image.new("I;16", SIZE).save(folder / names["depth"])
    Image.new("RGB", SIZE).save(folder / names["normals"])
    return path


def test_depth_and_normals_reach_a_layout_without_masks(shop: Path) -> None:
    render = add_render(add_with_depth(shop, 1), shop / "rooms", lambda _render, _out: None)
    assert (render.depth, render.normals) == (shop / "0001_depth.png", shop / "0001_normals.png")
    assert (render.depth_unit_mm, render.mask) == (0.5, None)


def test_the_default_layout_saves_depth_and_normals(shop: Path) -> None:
    target = shop / "rooms"
    add_render(add_with_depth(shop, 1), target, default_layout)
    add_render(add_plain(shop, 2), target, default_layout)
    first, second = rows(target)
    assert first["depth_file_name"] == "depth/shop_rooms_img_1.png"
    assert first["normals_file_name"] == "normals/shop_rooms_img_1.png"
    assert (target / first["depth_file_name"]).is_file()
    assert (target / first["normals_file_name"]).is_file()
    assert first["depth_unit_mm"] == 0.5
    keys = ("depth_file_name", "normals_file_name", "depth_unit_mm")
    assert [second[key] for key in keys] == [None] * 3


def test_a_script_may_write_text_in_another_encoding(tmp_path: Path) -> None:
    body = "def save(r, out):\n    (out / 'a.txt').write_bytes(bytes([0x43, 0xe9]))\n"
    assert try_layout(load_layout_script(script(tmp_path, body))).files == ["a.txt"]
