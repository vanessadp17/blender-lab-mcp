import json
from pathlib import Path

import pytest
from PIL import Image

from tests.mcp_helpers import call, server_for, write_phone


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
    saved = tmp_path / "assets" / "camera_profiles" / "custom" / "my_phone.json"
    assert data["path"] == str(saved)
    assert data["values"]["equivalent_focal_mm"] == 26
    assert json.loads(saved.read_text())["lenses"]["main"]["f_number"] == 1.6


def test_profile_from_photo_rejects_a_file_without_exif(tmp_path: Path) -> None:
    bare = tmp_path / "bare.jpg"
    Image.new("RGB", (64, 48)).save(bare)
    failed, _ = call(server_for(1, tmp_path), "profile_from_photo", path=str(bare), profile="x")
    assert failed
    assert not (tmp_path / "assets" / "camera_profiles" / "custom").exists()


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
    assert not (tmp_path / "assets" / "camera_profiles" / "custom").exists()


def test_instructions_mention_profiles(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "list_profiles" in server.instructions
