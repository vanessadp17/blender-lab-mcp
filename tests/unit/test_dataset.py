import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from blender_lab.dataset import (
    LayoutError,
    Render,
    add_render,
    build_index,
    default_layout,
    load_layout,
)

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
    save = load_layout(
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
    save = load_layout(script(tmp_path, "def save(render, out):\n    render.lables\n"))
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
        load_layout(script(tmp_path, body))


def test_a_missing_script_is_named_in_the_error(tmp_path: Path) -> None:
    with pytest.raises(LayoutError, match="gone"):
        load_layout(tmp_path / "gone.py")


def test_a_script_cannot_stop_the_server(shop: Path, tmp_path: Path) -> None:
    save = load_layout(script(tmp_path, "def save(render, out):\n    raise SystemExit\n"))
    with pytest.raises(LayoutError, match="SystemExit"):
        add_render(add_masked(shop, 1), shop / "chairs", save)
