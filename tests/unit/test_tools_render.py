import json
import time
from pathlib import Path
from typing import Any

import pytest
from mcp.server.fastmcp import FastMCP
from PIL import Image

from syren.bridge.client import BlenderClient
from syren.config import Settings
from syren.mcp_server import create_server
from tests.mcp_helpers import call, call_text, server_for
from tests.unit.fake_blender import (
    FakeBlender,
    arguments,
    asks_for_the_project,
    error,
    ok,
    renders_a_chair,
)


def render_info(tmp_path: Path, name: str = "0001.png") -> dict[str, object]:
    image = tmp_path / "out" / "untitled" / name
    image.parent.mkdir(parents=True, exist_ok=True)
    image.write_bytes(b"image")
    return {
        "image_path": str(image),
        "metadata_path": str(image.with_suffix(".json")),
        "number": 1,
        "project": "untitled",
        "format": "PNG",
        "engine": "CYCLES",
        "resolution_px": [4000, 3000],
    }


def test_render_camera_sends_the_format_engine_and_output_folder(tmp_path: Path) -> None:
    with FakeBlender(ok(render_info(tmp_path, "0001.jpg"))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "render_camera",
            format="jpeg",
            quality=90,
            engine="workbench",
            samples=8,
        )
    assert not failed
    assert data["number"] == 1
    code = fake.requests[0]["code"]
    assert "def render_image" in code
    assert f"'out_dir': {str(tmp_path / 'out')!r}" in code
    assert "'file_format': 'JPEG'" in code
    assert "'extension': '.jpg'" in code
    assert "'settings': {'quality': 90}" in code
    assert "'engine': 'BLENDER_WORKBENCH'" in code
    assert "'samples': 8" in code
    assert "'device': 'CPU'" in code
    assert "'camera_name'" not in code


def test_render_camera_defaults_to_a_cpu_cycles_png(tmp_path: Path) -> None:
    with FakeBlender(ok(render_info(tmp_path))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera")
    assert not failed
    code = fake.requests[0]["code"]
    assert "'file_format': 'PNG'" in code
    assert "'engine': 'CYCLES'" in code
    assert "'device': 'CPU'" in code
    assert "'settings': {}" in code
    assert "'object_mask': True" in code
    for switch in ("depth", "normals", "boxes"):
        assert f"'{switch}': False" in code


def test_render_camera_sends_the_camera_name_and_gpu_choice(tmp_path: Path) -> None:
    with FakeBlender(ok(render_info(tmp_path))) as fake:
        call(server_for(fake.port, tmp_path), "render_camera", camera_name="phone", device="gpu")
    code = fake.requests[0]["code"]
    assert "'camera_name': 'phone'" in code
    assert "'device': 'GPU'" in code


def test_render_camera_waits_longer_than_the_normal_timeout(tmp_path: Path) -> None:
    def slow(request: dict[str, object]) -> list[bytes]:
        time.sleep(0.6)
        return ok(render_info(tmp_path))(request)

    settings = Settings(render_timeout=5)
    with FakeBlender(slow) as fake:
        server = create_server(settings, BlenderClient("127.0.0.1", fake.port, 0.2))
        failed, _ = call(server, "render_camera")
    assert not failed


@pytest.mark.parametrize(
    "args",
    [
        {"format": "png", "quality": 90},
        {"format": "jpeg", "quality": 0},
        {"format": "jpeg", "quality": 101},
        {"format": "gif"},
        {"engine": "luxcore"},
        {"device": "tpu"},
        {"samples": 0},
    ],
)
def test_render_camera_rejects_bad_arguments_before_calling_blender(
    args: dict[str, object], tmp_path: Path
) -> None:
    with FakeBlender(ok(render_info(tmp_path))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera", **args)
    assert failed
    assert fake.requests == []


def test_render_camera_fails_when_the_image_is_not_on_disk(tmp_path: Path) -> None:
    info = render_info(tmp_path)
    Path(str(info["image_path"])).unlink()
    with FakeBlender(ok(info)) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera")
    assert failed


def test_instructions_mention_render_camera(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "render_camera" in server.instructions


FILE_KEYS = ["object_mask_path", "depth_path", "normals_path"]


@pytest.mark.parametrize("key", FILE_KEYS)
def test_render_camera_fails_when_a_file_is_not_on_disk(tmp_path: Path, key: str) -> None:
    info = render_info(tmp_path)
    metadata = Path(str(info["metadata_path"]))
    for name in FILE_KEYS:
        file = metadata.with_name(f"{name}.png")
        Image.new("I;16", (2, 1)).save(file)
        info[name] = str(file)
    render = {"object_mask": "object_mask_path.png", "labels": {}, "objects": []}
    metadata.write_text(json.dumps(render))
    with FakeBlender(ok(info)) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "render_camera")
        assert not failed
        assert data[key] == info[key]
        Path(str(info[key])).write_bytes(b"")
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera")
    assert failed


def test_render_camera_saves_into_a_dataset_and_keeps_no_second_copy(tmp_path: Path) -> None:
    with FakeBlender(renders_a_chair) as fake:
        server = server_for(fake.port, tmp_path)
        call(server, "render_camera", dataset="chairs")
        failed, data = call(server, "render_camera", dataset="chairs")
    assert not failed
    target = tmp_path / "out" / "shop" / "chairs"
    assert data == {
        "project": "shop",
        "dataset": "chairs",
        "dataset_path": str(target),
        "number": 2,
        "name": "shop_chairs_img_2",
        "labels": ["chair"],
        "format": "PNG",
        "engine": "CYCLES",
        "resolution_px": [2, 1],
    }
    assert len(list((target / "images").iterdir())) == 2
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["shop"]
    assert sorted(p.name for p in target.parent.iterdir()) == ["chairs", "chairs.state.json"]


def test_render_camera_adds_the_label_mask(tmp_path: Path) -> None:
    with FakeBlender(renders_a_chair) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "render_camera")
    assert not failed
    folder = tmp_path / "out" / "shop"
    assert data["mask_path"] == str(folder / "0001_mask.png")
    assert json.loads((folder / "0001.json").read_text())["mask"] == "0001_mask.png"
    with Image.open(folder / "0001_mask.png") as image:
        assert list(image.tobytes()) == [0, 1]


def layout_server(port: int, tmp_path: Path, body: str) -> FastMCP:
    script = tmp_path / "my_layout.py"
    script.write_text(body)
    settings = Settings(layout_script=script)
    return create_server(settings, BlenderClient("127.0.0.1", port, 1.0))


def test_render_camera_uses_the_layout_script_of_the_settings(tmp_path: Path) -> None:
    body = "def save(render, out):\n    (out / render.name).touch()\n"
    with FakeBlender(renders_a_chair) as fake:
        failed, _ = call(
            layout_server(fake.port, tmp_path, body), "render_camera", dataset="chairs"
        )
    assert not failed
    folder = tmp_path / "out" / "shop" / "chairs"
    assert [p.name for p in folder.iterdir()] == ["shop_chairs_img_1"]


def test_render_camera_keeps_the_render_when_the_layout_fails(tmp_path: Path) -> None:
    body = "def save(render, out):\n    render.lables\n"
    with FakeBlender(renders_a_chair) as fake:
        server = layout_server(fake.port, tmp_path, body)
        failed, message = call_text(server, "render_camera", dataset="chairs")
    assert failed
    (staging,) = (tmp_path / "out").glob("staging-*")
    assert (staging / "shop" / "0001.png").is_file()
    assert str(staging) in message
    assert "lables" in message


@pytest.mark.parametrize(
    ("dataset", "body"), [("../chairs", "def save(r, o): ..."), ("chairs", "def save(")]
)
def test_render_camera_checks_the_dataset_before_rendering(
    tmp_path: Path, dataset: str, body: str
) -> None:
    with FakeBlender(renders_a_chair) as fake:
        failed, _ = call(layout_server(fake.port, tmp_path, body), "render_camera", dataset=dataset)
    assert failed
    assert all(asks_for_the_project(request) for request in fake.requests)
    assert not (tmp_path / "out").exists()


def test_a_render_that_fails_in_blender_leaves_no_staging_folder(tmp_path: Path) -> None:
    def fails(request: dict[str, Any]) -> list[bytes]:
        known = asks_for_the_project(request)
        return renders_a_chair(request) if known else error("no camera")(request)

    with FakeBlender(fails) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera", dataset="chairs")
    assert failed
    assert list((tmp_path / "out").iterdir()) == []


def test_render_camera_passes_the_switches_and_adds_the_visible_boxes(tmp_path: Path) -> None:
    with FakeBlender(renders_a_chair) as fake:
        server = server_for(fake.port, tmp_path)
        failed, data = call(server, "render_camera", depth=True, normals=True, boxes=True)
    assert not failed
    code = fake.requests[0]["code"]
    for switch in ("depth", "normals", "boxes"):
        assert f"'{switch}': True" in code
    (entry,) = json.loads(Path(data["metadata_path"]).read_text())["objects"]
    assert entry["box_px"] == [1, 0, 2, 1]


def test_without_masks_or_boxes_blender_renders_no_object_mask(tmp_path: Path) -> None:
    with FakeBlender(ok(render_info(tmp_path))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera", masks=False)
    assert not failed
    assert "'object_mask': False" in fake.requests[0]["code"]


def test_boxes_without_masks_leave_no_mask_behind(tmp_path: Path) -> None:
    with FakeBlender(renders_a_chair) as fake:
        server = server_for(fake.port, tmp_path)
        failed, data = call(server, "render_camera", masks=False, boxes=True)
    assert not failed
    assert "'object_mask': True" in fake.requests[0]["code"]
    assert (data["mask_path"], data["object_mask_path"]) == (None, None)
    folder = tmp_path / "out" / "shop"
    assert sorted(p.name for p in folder.iterdir()) == ["0001.json", "0001.png"]
    meta = json.loads((folder / "0001.json").read_text())
    assert (meta["mask"], meta["object_mask"]) == (None, None)
    assert meta["objects"][0]["box_px"] == [1, 0, 2, 1]


def test_boxes_without_masks_reach_a_dataset(tmp_path: Path) -> None:
    with FakeBlender(renders_a_chair) as fake:
        server = server_for(fake.port, tmp_path)
        _, data = call(server, "render_camera", dataset="chairs", masks=False, boxes=True)
    assert data["labels"] == ["chair"]
    target = tmp_path / "out" / "shop" / "chairs"
    assert sorted(p.name for p in target.iterdir()) == ["images", "labels.json", "metadata.jsonl"]
    row = json.loads((target / "metadata.jsonl").read_text())
    assert (row["mask_file_name"], row["object_mask_file_name"]) == (None, None)
    assert row["objects"][0]["box_px"] == [1, 0, 2, 1]


def test_boxes_reach_a_dataset(tmp_path: Path) -> None:
    with FakeBlender(renders_a_chair) as fake:
        call(server_for(fake.port, tmp_path), "render_camera", dataset="chairs", boxes=True)
    row = json.loads((tmp_path / "out" / "shop" / "chairs" / "metadata.jsonl").read_text())
    assert row["objects"][0]["box_px"] == [1, 0, 2, 1]


def rendered(fake: FakeBlender) -> dict[str, Any]:
    (request,) = (r for r in fake.requests if not asks_for_the_project(r))
    return arguments(request)


def test_a_layout_decides_what_is_rendered_and_saved(tmp_path: Path) -> None:
    with FakeBlender(renders_a_chair) as fake:
        server = server_for(fake.port, tmp_path)
        failed, data = call(server, "render_camera", dataset="chairs", layout="yolo_detect")
    assert not failed
    sent = rendered(fake)
    assert sent["object_mask"] is True
    assert (sent["depth"], sent["normals"], sent["boxes"]) == (False, False, False)
    target = tmp_path / "out" / "shop" / "chairs"
    assert data == {
        "project": "shop",
        "dataset": "chairs",
        "dataset_path": str(target),
        "number": 1,
        "name": "shop_chairs_img_1",
        "labels": ["chair"],
        "layout": "yolo_detect",
        "split": "train",
        "engine": "CYCLES",
        "resolution_px": [2, 1],
    }
    assert sorted(p.relative_to(target).as_posix() for p in target.rglob("*.*")) == [
        "data.yaml",
        "images/train/shop_chairs_img_1.jpg",
        "labels/train/shop_chairs_img_1.txt",
    ]


def test_a_dataset_keeps_its_layout_and_takes_a_split_by_hand(tmp_path: Path) -> None:
    with FakeBlender(renders_a_chair) as fake:
        server = server_for(fake.port, tmp_path)
        call(server, "render_camera", dataset="chairs", layout="yolo_detect")
        _, data = call(server, "render_camera", dataset="chairs", split="val")
    assert (data["layout"], data["split"], data["number"]) == ("yolo_detect", "val", 2)


def test_the_layout_of_the_settings_is_used_for_new_datasets(tmp_path: Path) -> None:
    with FakeBlender(renders_a_chair) as fake:
        client = BlenderClient("127.0.0.1", fake.port, 1.0)
        server = create_server(Settings(layout="hf_flat"), client)
        _, data = call(server, "render_camera", dataset="chairs")
    assert data["layout"] == "hf_flat"
    assert "split" not in data


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ({"layout": "hf_flat"}, "uses the layout yolo_detect"),
        ({"split": "test"}, "unknown split 'test'; train, val"),
        ({"format": "png", "masks": False, "depth": True}, "leave out format, masks, depth"),
        ({"quality": 80, "normals": True, "boxes": True}, "leave out quality, normals, boxes"),
    ],
)
def test_what_does_not_fit_the_dataset_fails_before_rendering(
    tmp_path: Path, args: dict[str, Any], message: str
) -> None:
    with FakeBlender(renders_a_chair) as fake:
        server = server_for(fake.port, tmp_path)
        call(server, "render_camera", dataset="chairs", layout="yolo_detect")
        failed, text = call_text(server, "render_camera", dataset="chairs", **args)
    assert failed
    assert message in text
    assert rendered(fake)


@pytest.mark.parametrize("args", [{"layout": "hf_flat"}, {"split": "val"}])
def test_layout_and_split_need_a_dataset(tmp_path: Path, args: dict[str, Any]) -> None:
    with FakeBlender(renders_a_chair) as fake:
        failed, text = call_text(server_for(fake.port, tmp_path), "render_camera", **args)
    assert failed
    assert "need a dataset" in text
    assert fake.requests == []


def test_a_layout_that_needs_objects_warns_about_a_scene_without_labels(tmp_path: Path) -> None:
    with FakeBlender(lambda request: renders_a_chair(request, label=None)) as fake:
        server = server_for(fake.port, tmp_path)
        failed, data = call(server, "render_camera", dataset="chairs", layout="hf_flat")
        _, plain = call(server, "render_camera", dataset="plain")
    assert not failed
    assert "no object in the scene has a label" in data["warning"]
    assert "warning" not in plain


def test_a_project_opened_while_rendering_gets_no_image(tmp_path: Path) -> None:
    def another(request: dict[str, Any]) -> list[bytes]:
        if asks_for_the_project(request):
            return ok({"name": None, "path": None, "object_count": 0})(request)
        return renders_a_chair(request)

    with FakeBlender(another) as fake:
        server = server_for(fake.port, tmp_path)
        failed, text = call_text(server, "render_camera", dataset="chairs")
    assert failed
    assert "from untitled to shop" in text
    (staging,) = (tmp_path / "out").iterdir()
    assert str(staging) in text
