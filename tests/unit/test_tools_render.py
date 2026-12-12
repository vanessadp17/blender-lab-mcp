import time
from pathlib import Path

import pytest

from blender_lab.bridge.client import BlenderClient
from blender_lab.config import Settings
from blender_lab.mcp_server import create_server
from tests.mcp_helpers import call, server_for
from tests.unit.fake_blender import FakeBlender, ok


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

    settings = Settings(root=tmp_path, render_timeout=5)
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


@pytest.mark.parametrize("key", ["mask_path", "object_mask_path"])
def test_render_camera_fails_when_a_mask_is_not_on_disk(tmp_path: Path, key: str) -> None:
    info = render_info(tmp_path)
    for name in ("mask_path", "object_mask_path"):
        mask = tmp_path / f"{name}.png"
        mask.write_bytes(b"image")
        info[name] = str(mask)
    with FakeBlender(ok(info)) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "render_camera")
        assert not failed
        assert data[key] == info[key]
        Path(str(info[key])).write_bytes(b"")
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera")
    assert failed
