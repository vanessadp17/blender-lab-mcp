import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from tests.mcp_helpers import (
    HIGH,
    PHONE_LENS,
    WITH_MODES,
    ZOOM_LENS,
    ZOOMING,
    call,
    call_text,
    server_for,
    write_phone,
)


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
            "zoom": None,
        }
    ]
    assert data["broken"] == []


def exif_photo(
    path: Path, size: tuple[int, int] = (4032, 3024), focal: float = 5.1, equivalent: int = 26
) -> Path:
    exif = Image.Exif()
    exif[0x8769] = {37386: focal, 41989: equivalent, 33437: 1.6}
    Image.new("RGB", size).save(path, exif=exif)
    return path


def saved_photo(tmp_path: Path, photo: dict[str, Any], **given: Any) -> tuple[bool, str]:
    path = exif_photo(tmp_path / "photo.jpg", **photo)
    server = server_for(1, tmp_path)
    return call_text(server, "profile_from_photo", path=str(path), profile="mine", **given)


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


def test_a_photo_is_saved_as_a_mode_of_its_lens(tmp_path: Path) -> None:
    assert not saved_photo(tmp_path, {})[0]
    server = server_for(1, tmp_path)
    high = exif_photo(tmp_path / "high.jpg", (8064, 6048))
    failed, data = call(
        server, "profile_from_photo", path=str(high), profile="mine", mode="48mp", source="my own"
    )
    assert not failed, data
    assert (data["lens_name"], data["mode"]) == ("main", "48mp")
    assert data["values"] == {"resolution_px": [8064, 6048], "source": "my own"}
    assert data["sensor"]["equivalent_focal_mm"] == pytest.approx(26)


@pytest.mark.parametrize(
    ("photo", "given", "fault"),
    [
        ({}, {"mode": "48mp"}, "unknown profile 'mine'"),
        ({}, {"mode": "48mp", "name": "Mine"}, "leave out name"),
    ],
)
def test_a_mode_needs_a_saved_lens(
    tmp_path: Path, photo: dict[str, Any], given: dict[str, str], fault: str
) -> None:
    failed, text = saved_photo(tmp_path, photo, **given)
    assert failed
    assert fault in text


@pytest.mark.parametrize("lens", ["main", "tele"])
def test_a_photo_that_looks_like_a_zoomed_saved_lens_is_refused(tmp_path: Path, lens: str) -> None:
    assert not saved_photo(tmp_path, {})[0]
    failed, text = saved_photo(tmp_path, {"equivalent": 52}, lens=lens)
    assert failed
    assert "same 5.1 mm as the saved lens 'main', but a 35mm equivalent of 52 and not 26" in text
    assert "correct it with save_profile" in text


def test_the_same_lens_or_another_one_can_be_saved_from_a_photo(tmp_path: Path) -> None:
    assert not saved_photo(tmp_path, {})[0]
    assert not saved_photo(tmp_path, {})[0]
    failed, text = saved_photo(tmp_path, {"focal": 2.2, "equivalent": 13}, lens="ultrawide")
    assert not failed, text


@pytest.mark.parametrize(
    ("size", "warned"),
    [
        ((4032, 3024), False),
        ((3072, 4080), False),
        ((6000, 4000), False),
        ((4032, 2268), True),
        ((3024, 3024), True),
    ],
)
def test_a_photo_in_an_unusual_shape_is_saved_with_a_warning(
    tmp_path: Path, size: tuple[int, int], warned: bool
) -> None:
    failed, text = saved_photo(tmp_path, {"size": size})
    assert not failed, text
    assert ("is not 4:3 or 3:2, so it is probably cropped" in text) is warned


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


def test_save_profile_stores_a_lens_with_a_range(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    given = {"profile": "camera", "lens": "main", "resolution_px": [6000, 4000]}
    points = ZOOM_LENS["range"]
    failed, data = call(server, "save_profile", **given, range=points, sensor_width_mm=36)
    assert not failed, data
    assert data["values"]["range"] == points
    assert data["sensor"]["equivalent_focal_mm"] == pytest.approx(24, abs=0.01)
    _, listed = call(server, "list_profiles")
    assert listed["profiles"][0]["lenses"] == [{"name": "main", "range": points, "modes": []}]
    failed, text = call_text(
        server, "save_profile", **given, range=points, sensor_width_mm=36, f_number=2.8
    )
    assert failed
    assert "leave out f_number" in text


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


def test_a_copied_phone_gets_zoom_values_and_uses_them(tmp_path: Path) -> None:
    write_phone(tmp_path)
    server = server_for(1, tmp_path)
    call(server, "copy_profile", profile="phone_one", new_profile="mine")
    half = {"profile": "mine", "lens": "main", "mode": "2x", "equivalent_focal_mm": 52}
    failed, text = call_text(server, "save_mode", **half, zoom_from=2)
    assert failed
    assert "give max_zoom" in text
    failed, data = call(
        server,
        "save_profile",
        profile="mine",
        lens="main",
        focal_length_mm=5.1,
        equivalent_focal_mm=26,
        resolution_px=[4032, 3024],
        f_number=1.6,
        zoom_from=1,
        max_zoom=10,
    )
    assert not failed, data
    assert data["values"]["zoom_from"] == 1
    failed, data = call(server, "save_mode", **half, zoom_from=2)
    assert not failed, data
    assert data["values"]["zoom_from"] == 2
    _, listed = call(server, "list_profiles")
    mine = next(entry for entry in listed["profiles"] if entry["slug"] == "mine")
    assert mine["zoom"] == {
        "max_zoom": 10,
        "steps": [
            {"zoom_from": 1, "lens": "main"},
            {"zoom_from": 2, "lens": "main", "mode": "2x"},
        ],
    }


def saved_lenses(tmp_path: Path) -> dict[str, Any]:
    path = tmp_path / "assets" / "camera_profiles" / "custom" / "mine.json"
    return json.loads(path.read_text())["lenses"]


def test_zoom_values_alone_change_nothing_else(tmp_path: Path) -> None:
    write_phone(tmp_path, WITH_MODES)
    server = server_for(1, tmp_path)
    call(server, "copy_profile", profile="phone_one", new_profile="mine")
    main = {"profile": "mine", "lens": "main"}
    before = saved_lenses(tmp_path)["main"]
    failed, data = call(server, "save_profile", **main, zoom_from=1, max_zoom=30)
    assert not failed, data
    assert data["values"]["source"] == PHONE_LENS["source"]
    failed, data = call(server, "save_mode", **main, mode="2x", zoom_from=2)
    assert not failed, data
    modes = {**before["modes"], "2x": {**before["modes"]["2x"], "zoom_from": 2}}
    assert saved_lenses(tmp_path)["main"] == {**before, "zoom_from": 1, "modes": modes}
    failed, data = call(server, "save_profile", **main, max_zoom=20)
    assert not failed, data
    assert saved_lenses(tmp_path)["main"]["zoom_from"] == 1
    _, listed = call(server, "list_profiles")
    mine = next(entry for entry in listed["profiles"] if entry["slug"] == "mine")
    assert mine["zoom"]["max_zoom"] == 20


def test_a_mode_can_get_a_source_with_its_zoom(tmp_path: Path) -> None:
    write_phone(tmp_path, ZOOMING, max_zoom=25)
    server = server_for(1, tmp_path)
    call(server, "copy_profile", profile="phone_one", new_profile="mine")
    half = {"profile": "mine", "lens": "main", "mode": "2x"}
    failed, data = call(server, "save_mode", **half, zoom_from=3, source="the maker")
    assert not failed, data
    assert data["values"] == {"sensor_width_mm": 3.395, "zoom_from": 3, "source": "the maker"}


@pytest.mark.parametrize(
    ("tool", "given", "fault"),
    [
        ("save_profile", {"lens": "main"}, "give the values of the lens, or zoom_from or max_zoom"),
        ("save_profile", {"lens": "tele", "zoom_from": 5}, "has no lens 'tele'; it has main"),
        ("save_profile", {"lens": "main", "f_number": 2, "zoom_from": 1}, "resolution_px"),
        ("save_mode", {"lens": "main", "mode": "3x", "zoom_from": 3}, "give resolution_px or"),
        ("save_mode", {"lens": "main", "mode": "2x"}, "give resolution_px or"),
    ],
)
def test_zoom_values_alone_need_a_saved_lens_or_mode(
    tmp_path: Path, tool: str, given: dict[str, Any], fault: str
) -> None:
    write_phone(tmp_path, WITH_MODES)
    server = server_for(1, tmp_path)
    call(server, "copy_profile", profile="phone_one", new_profile="mine")
    before = saved_lenses(tmp_path)
    failed, text = call_text(server, tool, profile="mine", **given)
    assert failed
    assert fault in text
    assert saved_lenses(tmp_path) == before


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
