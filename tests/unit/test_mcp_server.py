import json
import time
from pathlib import Path

import pytest
from PIL import Image

from blender_lab.bridge.client import BlenderClient
from blender_lab.config import Settings
from blender_lab.mcp_server import create_server
from tests.mcp_helpers import call, server_for, write_phone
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


def test_list_profiles_reports_built_in_and_custom_devices(tmp_path: Path) -> None:
    write_phone(tmp_path)
    failed, data = call(server_for(1, tmp_path), "list_profiles")
    assert not failed
    assert data["profiles"] == [
        {
            "slug": "phone_one",
            "name": "Phone One",
            "maker": "Acme",
            "custom": False,
            "lenses": ["main"],
        }
    ]


def exif_photo(path: Path) -> Path:
    exif = Image.Exif()
    exif[0x8769] = {37386: 5.1, 41989: 26, 33437: 1.6}
    Image.new("RGB", (4032, 3024)).save(path, exif=exif)
    return path


def test_profile_from_photo_saves_a_custom_profile(tmp_path: Path) -> None:
    photo = exif_photo(tmp_path / "mine.jpg")
    failed, data = call(
        server_for(1, tmp_path),
        "profile_from_photo",
        path=str(photo),
        profile="my_phone",
        name="My phone",
    )
    assert not failed
    saved = tmp_path / "assets" / "profiles" / "custom" / "my_phone.json"
    assert data["path"] == str(saved)
    assert data["values"]["equivalent_focal_mm"] == 26
    assert json.loads(saved.read_text())["lenses"]["main"]["f_number"] == 1.6


def test_profile_from_photo_rejects_a_file_without_exif(tmp_path: Path) -> None:
    bare = tmp_path / "bare.jpg"
    Image.new("RGB", (64, 48)).save(bare)
    failed, _ = call(server_for(1, tmp_path), "profile_from_photo", path=str(bare), profile="x")
    assert failed
    assert not (tmp_path / "assets" / "profiles" / "custom").exists()


def test_save_profile_stores_typed_values(tmp_path: Path) -> None:
    failed, data = call(
        server_for(1, tmp_path),
        "save_profile",
        profile="typed",
        lens="main",
        focal_length_mm=5.1,
        sensor_width_mm=6.79,
        resolution_px=[4032, 3024],
        f_number=1.6,
    )
    assert not failed
    assert data["values"]["sensor_width_from"] == "typed"
    assert data["values"]["equivalent_focal_mm"] == pytest.approx(26, abs=0.2)
    failed, listed = call(server_for(1, tmp_path), "list_profiles")
    assert [entry["slug"] for entry in listed["profiles"]] == ["typed"]


@pytest.mark.parametrize(
    "args",
    [{"focal_length_mm": 0}, {"f_number": 0}, {"resolution_px": [0, 3024]}, {"profile": "../x"}],
)
def test_save_profile_rejects_bad_values(args: dict[str, object], tmp_path: Path) -> None:
    values = {
        "profile": "typed",
        "lens": "main",
        "focal_length_mm": 5.1,
        "sensor_width_mm": 6.79,
        "resolution_px": [4032, 3024],
        "f_number": 1.6,
    }
    failed, _ = call(server_for(1, tmp_path), "save_profile", **{**values, **args})
    assert failed
    assert not (tmp_path / "assets" / "profiles" / "custom").exists()


def test_instructions_mention_profiles(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "list_profiles" in server.instructions
