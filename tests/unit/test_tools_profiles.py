import json
from pathlib import Path

import pytest
from PIL import Image

from tests.mcp_helpers import HIGH, call, call_text, server_for, write_phone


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
            "lenses": [{"name": "main", "modes": []}],
        }
    ]
    assert data["broken"] == []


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
    assert "sensor_width_mm" not in data["values"]
    assert data["sensor"]["sensor_width_mm"] == pytest.approx(6.79, abs=0.005)
    assert json.loads(saved.read_text())["lenses"]["main"]["f_number"] == 1.6


def test_profile_from_photo_rejects_a_file_without_exif(tmp_path: Path) -> None:
    bare = tmp_path / "bare.jpg"
    Image.new("RGB", (64, 48)).save(bare)
    failed, _ = call(server_for(1, tmp_path), "profile_from_photo", path=str(bare), profile="x")
    assert failed
    assert not (tmp_path / "assets" / "camera_profiles" / "custom").exists()


@pytest.mark.parametrize("size", [{"sensor_width_mm": 6.79}, {"equivalent_focal_mm": 26}])
def test_save_profile_stores_typed_values(tmp_path: Path, size: dict[str, float]) -> None:
    failed, data = call(
        server_for(1, tmp_path),
        "save_profile",
        profile="typed",
        lens="main",
        focal_length_mm=5.1,
        resolution_px=[4032, 3024],
        f_number=1.6,
        **size,
    )
    assert not failed
    assert data["values"].items() >= size.items()
    assert data["sensor"]["sensor_width_mm"] == pytest.approx(6.79, abs=0.005)
    assert data["sensor"]["equivalent_focal_mm"] == pytest.approx(26, abs=0.02)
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


@pytest.mark.parametrize("sizes", [{}, {"sensor_width_mm": 6.79, "equivalent_focal_mm": 26}])
def test_save_profile_takes_the_sensor_size_in_one_way(
    tmp_path: Path, sizes: dict[str, float]
) -> None:
    failed, text = call_text(
        server_for(1, tmp_path),
        "save_profile",
        profile="typed",
        lens="main",
        focal_length_mm=5.1,
        resolution_px=[4032, 3024],
        f_number=1.6,
        **sizes,
    )
    assert failed
    assert "give one of equivalent_focal_mm and sensor_width_mm" in text
    assert not (tmp_path / "assets" / "camera_profiles" / "custom").exists()


def test_a_built_in_phone_is_copied_and_gets_a_mode(tmp_path: Path) -> None:
    write_phone(tmp_path)
    server = server_for(1, tmp_path)
    failed, copied = call(server, "copy_profile", profile="phone_one", new_profile="mine")
    assert not failed, copied
    saved = tmp_path / "assets" / "camera_profiles" / "custom" / "mine.json"
    assert copied == {"profile": "mine", "copied_from": "phone_one", "path": str(saved)}
    failed, data = call(
        server, "save_mode", profile="mine", lens="main", mode="48mp", resolution_px=[8064, 6048]
    )
    assert not failed, data
    assert data["mode"] == "48mp"
    assert data["values"] == {"resolution_px": [8064, 6048], "source": "typed by hand"}
    assert data["sensor"]["sensor_width_mm"] == pytest.approx(6.79)
    assert data["path"] == str(saved)
    _, listed = call(server, "list_profiles")
    mine = next(entry for entry in listed["profiles"] if entry["slug"] == "mine")
    assert mine["lenses"] == [{"name": "main", "modes": ["48mp"]}]


def test_save_mode_takes_part_of_the_sensor_and_a_source(tmp_path: Path) -> None:
    write_phone(tmp_path)
    server = server_for(1, tmp_path)
    call(server, "copy_profile", profile="phone_one", new_profile="mine")
    given = {"profile": "mine", "lens": "main", "mode": "2x"}
    failed, data = call(server, "save_mode", **given, sensor_width_mm=3.395, source="maker")
    assert not failed, data
    assert data["values"] == {"sensor_width_mm": 3.395, "source": "maker"}
    assert data["sensor"]["equivalent_focal_mm"] == pytest.approx(52, abs=0.05)
    for sizes, fault in (
        ({}, "give resolution_px or the size of the sensor"),
        ({"sensor_width_mm": 3, "equivalent_focal_mm": 52}, "not both"),
    ):
        failed, text = call_text(server, "save_mode", **given, **sizes)
        assert failed
        assert fault in text


def test_saving_a_lens_reports_the_modes_it_kept(tmp_path: Path) -> None:
    write_phone(tmp_path)
    server = server_for(1, tmp_path)
    call(server, "copy_profile", profile="phone_one", new_profile="mine")
    size = HIGH["resolution_px"]
    call(server, "save_mode", profile="mine", lens="main", mode="48mp", resolution_px=size)
    failed, data = call(
        server,
        "save_profile",
        profile="mine",
        lens="main",
        focal_length_mm=5.1,
        sensor_width_mm=6.8,
        resolution_px=[4032, 3024],
        f_number=1.8,
    )
    assert not failed, data
    assert data["values"]["modes"].keys() == {"48mp"}


def test_instructions_mention_profiles(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "list_profiles" in server.instructions
