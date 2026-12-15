import json
import re
from pathlib import Path
from typing import Any

import pydantic
import pytest

from syren.profiles import (
    Lens,
    Mode,
    Profile,
    copy_profile,
    list_profiles,
    load_lens,
    load_profile,
    save_mode,
    save_profile,
    zoom_step,
)

LENS: dict[str, Any] = {
    "focal_length_mm": 5.1,
    "equivalent_focal_mm": 26,
    "resolution_px": [4032, 3024],
    "f_number": 1.6,
    "source": "https://example.test/exif",
}
TYPED = {**LENS, "equivalent_focal_mm": None, "sensor_width_mm": 6.79}
HIGH: dict[str, Any] = {"resolution_px": [8064, 6048], "source": "https://example.test/48mp"}
ZOOM: dict[str, Any] = {
    "range": [{"focal_length_mm": 24, "f_number": 2.8}, {"focal_length_mm": 70, "f_number": 4}],
    "sensor_width_mm": 36,
    "resolution_px": [6000, 4000],
    "source": "https://example.test/zoom",
}
OLD = {**LENS, "sensor_width_mm": 6.79, "sensor_width_from": "exif"}


def write_profile(folder: Path, slug: str, lenses: dict[str, Any] | None = None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    data = {"name": slug.title(), "maker": "Acme", "lenses": lenses or {"main": LENS}}
    (folder / f"{slug}.json").write_text(json.dumps(data))


def test_a_consistent_lens_is_accepted() -> None:
    lens = Lens.model_validate(LENS)
    assert lens.resolution_px == (4032, 3024)


def test_either_sensor_size_gives_the_other() -> None:
    from_equivalent = Lens.model_validate(LENS).sensor_sizes()
    assert from_equivalent["equivalent_focal_mm"] == pytest.approx(26)
    assert from_equivalent["sensor_width_mm"] == pytest.approx(6.79, abs=0.005)
    from_width = Lens.model_validate(TYPED).sensor_sizes()
    assert from_width["equivalent_focal_mm"] == pytest.approx(26, abs=0.02)
    assert from_width["sensor_width_mm"] == pytest.approx(6.79)


def test_a_full_frame_lens_is_its_own_equivalent() -> None:
    frame = {"sensor_width_mm": 36, "resolution_px": [6000, 4000], "focal_length_mm": 50}
    sizes = Lens.model_validate({**TYPED, **frame}).sensor_sizes()
    assert sizes["equivalent_focal_mm"] == pytest.approx(50, abs=0.01)


@pytest.mark.parametrize(
    "sizes",
    [
        {"equivalent_focal_mm": 26, "sensor_width_mm": 6.79},
        {"equivalent_focal_mm": None, "sensor_width_mm": None},
    ],
)
def test_a_lens_gives_its_sensor_size_in_exactly_one_way(sizes: dict[str, Any]) -> None:
    with pytest.raises(pydantic.ValidationError, match="one of equivalent_focal_mm") as caught:
        Lens.model_validate({**LENS, **sizes})
    assert caught.value.error_count() == 1


@pytest.mark.parametrize(
    ("origin", "spare"),
    [
        ("exif", "sensor_width_mm"),
        ("pixel_pitch", "equivalent_focal_mm"),
        ("typed", "equivalent_focal_mm"),
    ],
)
def test_a_file_in_the_old_format_says_what_to_delete(
    tmp_path: Path, origin: str, spare: str
) -> None:
    old = {**OLD, "sensor_width_from": origin}
    write_profile(tmp_path / "custom", "mine", {"main": old})
    with pytest.raises(
        ValueError, match=r"mine\.json is not a valid profile; lenses\.main"
    ) as caught:
        load_profile(tmp_path, "mine")
    assert f"old profile format, delete sensor_width_from and {spare}" in str(caught.value)
    fixed = {key: old[key] for key in old if key not in ("sensor_width_from", spare)}
    write_profile(tmp_path / "custom", "mine", {"main": fixed})
    sizes = load_lens(tmp_path, "mine", "main").sensor_sizes()
    assert sizes["sensor_width_mm"] == pytest.approx(6.79, abs=0.005)


@pytest.mark.parametrize(
    "change",
    [
        {"focal_length_mm": 0},
        {"equivalent_focal_mm": -1},
        {"f_number": 0},
        {"resolution_px": [0, 3024]},
        {"resolution_px": [4032]},
        {"source": ""},
        {"colour": "red"},
    ],
)
def test_a_lens_with_bad_values_is_rejected(change: dict[str, Any]) -> None:
    with pytest.raises(pydantic.ValidationError):
        Lens.model_validate({**LENS, **change})


@pytest.mark.parametrize(
    ("change", "fault"),
    [
        ({"focal_length_mm": 24}, "leave out focal_length_mm"),
        ({"focal_length_mm": 24, "f_number": 2.8}, "leave out focal_length_mm and f_number"),
        ({"equivalent_focal_mm": 24}, "leave out equivalent_focal_mm"),
        ({"sensor_width_mm": None}, "a range needs sensor_width_mm"),
        ({"range": ZOOM["range"][::-1]}, "from the wide end to the long end"),
        ({"range": ZOOM["range"][:1] * 2}, "from the wide end to the long end"),
        ({"range": ZOOM["range"][:1]}, "at least 2 items"),
        ({"zoom_from": 1}, "a range zooms by focal length, so leave out zoom_from"),
        ({"modes": {"48mp": {**HIGH, "zoom_from": 1}}}, "so leave out zoom_from"),
        (
            {"modes": {"dx": {"equivalent_focal_mm": 36, "source": "x"}}},
            "the mode 'dx' needs sensor_width_mm",
        ),
    ],
)
def test_a_range_that_makes_no_sense_names_its_fault(change: dict[str, Any], fault: str) -> None:
    with pytest.raises(pydantic.ValidationError, match=fault) as caught:
        Lens.model_validate({**ZOOM, **change})
    assert caught.value.error_count() == 1


@pytest.mark.parametrize("missing", ["focal_length_mm", "f_number"])
def test_a_lens_without_a_range_needs_both_values(missing: str) -> None:
    with pytest.raises(pydantic.ValidationError, match="give focal_length_mm and f_number, or a"):
        Lens.model_validate({**LENS, missing: None})


def test_a_zoom_lens_starts_at_its_wide_end() -> None:
    lens = Lens.model_validate(ZOOM)
    assert (lens.focal_at(), lens.focal_at(50)) == (24, 50)
    assert lens.sensor_sizes()["equivalent_focal_mm"] == pytest.approx(24, abs=0.01)
    assert lens.sensor_sizes(50)["equivalent_focal_mm"] == pytest.approx(50, abs=0.01)


def test_a_fixed_lens_stays_at_its_focal_length() -> None:
    lens = Lens.model_validate(LENS)
    assert (lens.focal_at(), lens.focal_at(50), lens.widest_at(5.1)) == (5.1, 5.1, 1.6)


@pytest.mark.parametrize("focal", [23.9, 70.1])
def test_a_focal_length_outside_the_range_is_refused(focal: float) -> None:
    with pytest.raises(ValueError, match=rf"zooms from 24 to 70 mm, not to {focal} mm"):
        Lens.model_validate(ZOOM).focal_at(focal)


@pytest.mark.parametrize(("focal", "widest"), [(24, 2.8), (50, 3.5), (60, 4), (70, 4)])
def test_the_aperture_is_known_at_a_point_and_between_equal_ones(
    focal: float, widest: float
) -> None:
    points = [(24, 2.8), (50, 3.5), (55, 4), (70, 4)]
    steps = [{"focal_length_mm": mm, "f_number": f} for mm, f in points]
    assert Lens.model_validate({**ZOOM, "range": steps}).widest_at(focal) == widest


def test_an_aperture_between_two_points_is_not_guessed() -> None:
    with pytest.raises(ValueError, match=r"f/2\.8 at 24 mm and f/4 at 70 mm.*give f_number"):
        Lens.model_validate(ZOOM).widest_at(50)


def test_a_mode_of_a_zoom_lens_zooms_too(tmp_path: Path) -> None:
    modes = {"dx": {"sensor_width_mm": 23.5, "resolution_px": [3900, 2600], "source": "x"}}
    write_profile(tmp_path / "custom", "mine", {"main": with_modes(modes, ZOOM)})
    mode = load_lens(tmp_path, "mine", "main", "dx")
    assert (mode.focal_at(), mode.focal_at(70), mode.widest_at(70)) == (24, 70, 4)
    assert mode.sensor_sizes()["sensor_width_mm"] == 23.5


def test_a_saved_zoom_lens_is_loaded_back_and_listed_with_its_range(tmp_path: Path) -> None:
    path = save_profile(tmp_path, "mine", "main", Lens.model_validate(ZOOM))
    assert json.loads(path.read_text())["lenses"]["main"] == ZOOM
    (listed,) = [p for p in list_profiles(tmp_path)["profiles"] if p["slug"] == "mine"]
    assert listed["lenses"] == [{"name": "main", "range": ZOOM["range"], "modes": []}]


def test_a_profile_needs_at_least_one_lens() -> None:
    with pytest.raises(pydantic.ValidationError):
        Profile.model_validate({"name": "Empty", "maker": "Acme", "lenses": {}})


def with_modes(modes: dict[str, Any], lens: dict[str, Any] = LENS) -> dict[str, Any]:
    return {**lens, "modes": modes}


def test_a_mode_takes_the_rest_from_its_lens(tmp_path: Path) -> None:
    write_profile(tmp_path / "custom", "mine", {"main": with_modes({"48mp": HIGH})})
    plain = load_lens(tmp_path, "mine", "main")
    mode = load_lens(tmp_path, "mine", "main", "48mp")
    assert mode.resolution_px == (8064, 6048)
    assert mode.source == HIGH["source"]
    assert (mode.focal_length_mm, mode.f_number) == (5.1, 1.6)
    assert mode.sensor_sizes() == pytest.approx(plain.sensor_sizes())


@pytest.mark.parametrize("size", [{"equivalent_focal_mm": 52}, {"sensor_width_mm": 3.394}])
@pytest.mark.parametrize("lens", [LENS, TYPED])
def test_a_mode_may_use_part_of_the_sensor(
    tmp_path: Path, lens: dict[str, Any], size: dict[str, float]
) -> None:
    modes = {"2x": {**size, "source": "x"}}
    write_profile(tmp_path / "custom", "mine", {"main": with_modes(modes, lens)})
    mode = load_lens(tmp_path, "mine", "main", "2x")
    assert mode.resolution_px == (4032, 3024)
    assert mode.sensor_sizes()["equivalent_focal_mm"] == pytest.approx(52, abs=0.05)
    assert mode.sensor_sizes()["sensor_width_mm"] == pytest.approx(3.394, abs=0.005)


@pytest.mark.parametrize(
    ("modes", "part", "detail"),
    [
        ({}, 1, None),
        ({}, 0.5, 2016),
        ({"48mp": HIGH}, 1, None),
        ({"48mp": HIGH}, 0.5, 4032),
        ({"48mp": HIGH}, 0.25, 2016),
        # what this mode makes is enlarged, so its pixels do not count
        ({"2x": {"equivalent_focal_mm": 52, "source": "x"}}, 0.5, 2016),
        # 35mm equivalents are rounded, so a percent is no smaller part
        ({"48mp": HIGH}, 0.995, None),
    ],
)
def test_part_of_the_sensor_has_the_pixels_of_the_sharpest_full_mode(
    modes: dict[str, Any], part: float, detail: int | None
) -> None:
    lens = Lens.model_validate(with_modes(modes))
    assert lens.detail_width_px(part * lens.sensor_sizes()["sensor_width_mm"]) == detail


def test_a_mode_in_another_shape_keeps_the_width_of_the_sensor(tmp_path: Path) -> None:
    modes = {"wide": {"resolution_px": [4032, 2268], "source": "x"}}
    write_profile(tmp_path / "custom", "mine", {"main": with_modes(modes)})
    width = load_lens(tmp_path, "mine", "main", "wide").sensor_sizes()["sensor_width_mm"]
    assert width == pytest.approx(6.79, abs=0.005)


@pytest.mark.parametrize(
    ("name", "mode", "fault"),
    [
        ("48mp", {"source": "x"}, "give resolution_px or the size of the sensor"),
        (
            "2x",
            {"sensor_width_mm": 3, "equivalent_focal_mm": 52, "source": "x"},
            "give one of equivalent_focal_mm and sensor_width_mm, not both",
        ),
        ("48mp", {"resolution_px": [8064, 6048]}, "source: Field required"),
        ("48mp", {**HIGH, "f_number": 2}, "f_number: Extra inputs are not permitted"),
        ("48 MP", HIGH, "String should match pattern"),
        ("48mp", {**HIGH, "resolution_px": [8064, 4536]}, "8064 x 4536, which is 36.6 megapixels"),
        ("raw_48mp", {**HIGH, "resolution_px": [806, 604]}, "'raw_48mp' is 806 x 604"),
        ("48mp", {"sensor_width_mm": 3, "source": "x"}, "'48mp' is 4032 x 3024"),
    ],
)
def test_a_mode_that_makes_no_sense_names_its_fault(
    tmp_path: Path, name: str, mode: dict[str, Any], fault: str
) -> None:
    write_profile(tmp_path / "custom", "mine", {"main": with_modes({name: mode})})
    with pytest.raises(ValueError, match=r"mine\.json is not a valid profile; lenses\.main") as err:
        load_profile(tmp_path, "mine")
    assert fault in str(err.value)


@pytest.mark.parametrize(
    ("name", "size"),
    [("48mp", [8064, 6048]), ("50mp", [8160, 6120]), ("200mp", [16320, 12240]), ("raw_mp", [4, 3])],
)
def test_a_megapixel_name_may_be_a_little_off(name: str, size: list[int]) -> None:
    modes = {name: {"resolution_px": size, "source": "x"}}
    assert list(Lens.model_validate(with_modes(modes)).modes) == [name]


def test_an_unknown_mode_names_the_ones_that_exist(tmp_path: Path, builtin_dir: Path) -> None:
    both = {"48mp": HIGH, "2x": {"equivalent_focal_mm": 52, "source": "x"}}
    write_profile(builtin_dir, "phone_one", {"main": with_modes(both), "tele": LENS})
    with pytest.raises(ValueError, match="'main' of 'phone_one' has no mode '50mp'; it has 48mp, "):
        load_lens(tmp_path, "phone_one", "main", "50mp")
    with pytest.raises(ValueError, match="'tele' of 'phone_one' has no mode '48mp'; it has none"):
        load_lens(tmp_path, "phone_one", "tele", "48mp")


def test_a_profile_is_loaded_by_its_file_name(tmp_path: Path, builtin_dir: Path) -> None:
    write_profile(builtin_dir, "phone_one", {"main": LENS, "wide": {**LENS, "f_number": 2.4}})
    profile = load_profile(tmp_path, "phone_one")
    assert profile.name == "Phone_One"
    assert set(profile.lenses) == {"main", "wide"}
    assert profile.lenses["wide"].f_number == 2.4


def test_an_unknown_profile_names_the_ones_that_exist(tmp_path: Path, builtin_dir: Path) -> None:
    write_profile(builtin_dir, "phone_one")
    with pytest.raises(ValueError, match="phone_one"):
        load_profile(tmp_path, "ghost")


def test_a_broken_profile_names_its_file_and_each_fault(tmp_path: Path) -> None:
    broken = {"main": {**LENS, "f_number": 0}, "tele": {**LENS, "colour": "red"}}
    write_profile(tmp_path / "custom", "mine", broken)
    path = str(tmp_path / "custom" / "mine.json")
    with pytest.raises(ValueError, match="is not a valid profile") as load:
        load_profile(tmp_path, "mine")
    with pytest.raises(ValueError, match="is not a valid profile") as save:
        save_profile(tmp_path, "mine", "wide", Lens.model_validate(LENS))
    for caught in (load, save):
        text = str(caught.value)
        assert text.startswith(path)
        assert "lenses.main.f_number: Input should be greater than 0" in text
        assert "lenses.tele.colour: Extra inputs are not permitted" in text


def test_a_lens_that_is_not_an_object_names_its_file(tmp_path: Path) -> None:
    write_profile(tmp_path / "custom", "mine", {"main": 5})
    with pytest.raises(ValueError, match=r"mine\.json is not a valid profile; lenses\.main"):
        load_profile(tmp_path, "mine")


def test_a_lens_is_found_by_its_name(tmp_path: Path, builtin_dir: Path) -> None:
    write_profile(builtin_dir, "phone_one", {"main": LENS, "wide": {**LENS, "f_number": 2.4}})
    assert load_lens(tmp_path, "phone_one", "wide").f_number == 2.4


def test_an_unknown_lens_names_the_ones_that_exist(tmp_path: Path, builtin_dir: Path) -> None:
    write_profile(builtin_dir, "phone_one", {"main": LENS, "wide": LENS})
    with pytest.raises(ValueError, match="has no lens 'tele'; it has main, wide"):
        load_lens(tmp_path, "phone_one", "tele")


def test_a_custom_profile_is_found_beside_the_built_in_ones(tmp_path: Path) -> None:
    write_profile(tmp_path / "custom", "mine")
    assert load_profile(tmp_path, "mine").maker == "Acme"


def test_listing_marks_built_in_and_custom_profiles(tmp_path: Path, builtin_dir: Path) -> None:
    write_profile(builtin_dir, "phone_one")
    lenses = {"main": with_modes({"48mp": HIGH}), "tele": LENS}
    write_profile(tmp_path / "custom", "mine", lenses)
    listed = {entry["slug"]: entry for entry in list_profiles(tmp_path)["profiles"]}
    assert listed["phone_one"]["custom"] is False
    assert listed["mine"]["custom"] is True
    assert listed["mine"]["lenses"] == [
        {"name": "main", "modes": ["48mp"]},
        {"name": "tele", "modes": []},
    ]
    assert listed["mine"]["zoom"] is None


def zoom_phone(folder: Path, slug: str = "mine", **changed: Any) -> None:
    half = {"equivalent_focal_mm": 52, "source": "x", "zoom_from": 2}
    lenses = {
        "tele": {**LENS, "zoom_from": 5},
        "main": {**with_modes({"48mp": HIGH, "2x": half}), "zoom_from": 1},
        "ultrawide": {**LENS, "zoom_from": 0.5},
        "macro": LENS,
    }
    folder.mkdir(parents=True, exist_ok=True)
    data = {"name": "Mine", "maker": "Acme", "max_zoom": 25, "lenses": lenses, **changed}
    (folder / f"{slug}.json").write_text(json.dumps(data))


@pytest.mark.parametrize(
    ("zoom", "lens", "mode", "start"),
    [
        (0.5, "ultrawide", None, 0.5),
        (0.99, "ultrawide", None, 0.5),
        (1, "main", None, 1),
        (1.99, "main", None, 1),
        (2, "main", "2x", 2),
        (4.99, "main", "2x", 2),
        (5, "tele", None, 5),
        (25, "tele", None, 5),
    ],
)
def test_a_zoom_takes_the_last_lens_or_mode_it_reaches(
    tmp_path: Path, zoom: float, lens: str, mode: str | None, start: float
) -> None:
    zoom_phone(tmp_path / "custom")
    assert zoom_step(tmp_path, "mine", zoom) == (start, lens, mode)


@pytest.mark.parametrize("zoom", [0.49, 25.1])
def test_a_zoom_the_phone_does_not_have_gives_its_range(tmp_path: Path, zoom: float) -> None:
    zoom_phone(tmp_path / "custom")
    with pytest.raises(ValueError, match=rf"'mine' zooms from 0\.5x to 25x, not {zoom}x"):
        zoom_step(tmp_path, "mine", zoom)


def test_a_phone_without_zoom_values_names_its_lenses(tmp_path: Path) -> None:
    write_profile(tmp_path / "custom", "mine", {"main": LENS, "tele": LENS})
    with pytest.raises(ValueError, match="'mine' has no zoom values; pick a lens: main, tele"):
        zoom_step(tmp_path, "mine", 2)


@pytest.mark.parametrize(
    ("changed", "fault"),
    [
        ({"max_zoom": None}, "zoom_from needs the highest zoom of the phone, give max_zoom"),
        ({"max_zoom": 4}, "max_zoom is 4x, but 'tele' starts at 5x"),
        (
            {"lenses": {"a": {**LENS, "zoom_from": 1}, "b": {**LENS, "zoom_from": 1}}},
            "'a' and 'b' both start at 1x",
        ),
        (
            {
                "lenses": {
                    "main": {
                        **with_modes({"2x": {**HIGH, "zoom_from": 1}}),
                        "zoom_from": 1,
                    }
                }
            },
            "'main' and 'main' 2x both start at 1x",
        ),
        ({"max_zoom": 0}, "max_zoom: Input should be greater than 0"),
    ],
)
def test_zoom_values_that_do_not_fit_together_are_refused(
    tmp_path: Path, changed: dict[str, Any], fault: str
) -> None:
    zoom_phone(tmp_path / "custom", **changed)
    with pytest.raises(ValueError, match=re.escape(fault)):
        load_profile(tmp_path, "mine")


def test_listing_shows_where_each_lens_and_mode_takes_over(tmp_path: Path) -> None:
    zoom_phone(tmp_path / "custom")
    [mine] = [entry for entry in list_profiles(tmp_path)["profiles"] if entry["slug"] == "mine"]
    assert mine["zoom"] == {
        "max_zoom": 25,
        "steps": [
            {"zoom_from": 0.5, "lens": "ultrawide"},
            {"zoom_from": 1, "lens": "main"},
            {"zoom_from": 2, "lens": "main", "mode": "2x"},
            {"zoom_from": 5, "lens": "tele"},
        ],
    }


def test_a_missing_profiles_folder_lists_nothing(tmp_path: Path) -> None:
    assert list_profiles(tmp_path / "nowhere") == {"profiles": [], "broken": []}


@pytest.mark.parametrize(
    ("content", "fault"),
    [
        (json.dumps({"name": "Mine", "maker": "x", "lenses": {"main": OLD}}), "old profile format"),
        ("{not json", "Invalid JSON"),
        ("\U000000ff", "utf-8"),
    ],
)
def test_a_broken_profile_is_listed_apart_from_the_good_ones(
    tmp_path: Path, builtin_dir: Path, content: str, fault: str
) -> None:
    write_profile(builtin_dir, "phone_one")
    write_profile(tmp_path / "custom", "yours")
    path = tmp_path / "custom" / "mine.json"
    path.write_bytes(content.encode("latin-1"))
    listed = list_profiles(tmp_path)
    assert [entry["slug"] for entry in listed["profiles"]] == ["phone_one", "yours"]
    [broken] = listed["broken"]
    assert broken["slug"] == "mine"
    assert str(path) in broken["error"]
    assert fault in broken["error"]


def test_a_saved_profile_is_loaded_back_from_the_custom_folder(tmp_path: Path) -> None:
    path = save_profile(tmp_path, "mine", "main", Lens.model_validate(LENS), name="My phone")
    assert path == tmp_path / "custom" / "mine.json"
    profile = load_profile(tmp_path, "mine")
    assert profile.name == "My phone"
    assert profile.maker == "custom"
    assert profile.lenses["main"] == Lens.model_validate(LENS)


@pytest.mark.parametrize(
    ("lens", "written"), [(LENS, "equivalent_focal_mm"), (TYPED, "sensor_width_mm")]
)
def test_a_saved_file_holds_only_the_sensor_size_it_was_given(
    tmp_path: Path, lens: dict[str, Any], written: str
) -> None:
    path = save_profile(tmp_path, "mine", "main", Lens.model_validate(lens))
    saved = json.loads(path.read_text())["lenses"]["main"]
    assert saved.keys() & {"equivalent_focal_mm", "sensor_width_mm"} == {written}


def test_saving_a_second_lens_keeps_the_first(tmp_path: Path) -> None:
    save_profile(tmp_path, "mine", "main", Lens.model_validate(LENS))
    save_profile(tmp_path, "mine", "tele", Lens.model_validate({**LENS, "f_number": 2.8}))
    assert set(load_profile(tmp_path, "mine").lenses) == {"main", "tele"}


def test_saving_a_lens_keeps_the_name_and_maker_of_the_profile(tmp_path: Path) -> None:
    write_profile(tmp_path / "custom", "mine")
    save_profile(tmp_path, "mine", "tele", Lens.model_validate(LENS))
    profile = load_profile(tmp_path, "mine")
    assert (profile.name, profile.maker) == ("Mine", "Acme")


def test_saving_an_existing_lens_replaces_it(tmp_path: Path) -> None:
    save_profile(tmp_path, "mine", "main", Lens.model_validate(LENS))
    save_profile(tmp_path, "mine", "main", Lens.model_validate({**LENS, "f_number": 2.2}))
    assert load_profile(tmp_path, "mine").lenses["main"].f_number == 2.2


def test_replacing_a_lens_keeps_its_modes(tmp_path: Path) -> None:
    write_profile(tmp_path / "custom", "mine", {"main": with_modes({"48mp": HIGH})})
    save_profile(tmp_path, "mine", "main", Lens.model_validate({**LENS, "f_number": 2.2}))
    lens = load_profile(tmp_path, "mine").lenses["main"]
    assert lens.f_number == 2.2
    assert lens.modes == {"48mp": Mode.model_validate(HIGH)}


def test_a_lens_is_saved_with_its_zoom_and_the_highest_one(tmp_path: Path) -> None:
    wide = Lens.model_validate({**LENS, "zoom_from": 0.5})
    path = save_profile(tmp_path, "mine", "ultrawide", wide, max_zoom=10)
    written = json.loads(path.read_text())
    assert (written["max_zoom"], written["lenses"]["ultrawide"]["zoom_from"]) == (10, 0.5)
    save_profile(tmp_path, "mine", "main", Lens.model_validate({**LENS, "zoom_from": 1}))
    assert zoom_step(tmp_path, "mine", 10).lens == "main"
    save_profile(tmp_path, "mine", "macro", Lens.model_validate(LENS), max_zoom=5)
    assert load_profile(tmp_path, "mine").max_zoom == 5


def test_replacing_a_lens_or_mode_keeps_where_it_takes_over(tmp_path: Path) -> None:
    zoom_phone(tmp_path / "custom")
    save_profile(tmp_path, "mine", "tele", Lens.model_validate({**LENS, "f_number": 2.2}))
    save_mode(tmp_path, "mine", "main", "2x", Mode(equivalent_focal_mm=50, source="x"))
    profile = load_profile(tmp_path, "mine")
    assert (profile.lenses["tele"].f_number, profile.lenses["tele"].zoom_from) == (2.2, 5)
    assert profile.lenses["main"].modes["2x"].zoom_from == 2
    save_profile(tmp_path, "mine", "tele", Lens.model_validate({**LENS, "zoom_from": 4}))
    assert zoom_step(tmp_path, "mine", 4).lens == "tele"


def test_a_range_in_place_of_a_phone_lens_drops_where_it_took_over(tmp_path: Path) -> None:
    zoom_phone(tmp_path / "custom")
    save_profile(tmp_path, "mine", "tele", Lens.model_validate(ZOOM))
    assert load_profile(tmp_path, "mine").lenses["tele"].zoom_from is None


def test_a_mode_whose_zoom_clashes_is_not_saved(tmp_path: Path) -> None:
    zoom_phone(tmp_path / "custom")
    before = (tmp_path / "custom" / "mine.json").read_bytes()
    with pytest.raises(ValueError, match="both start at 5x"):
        save_mode(tmp_path, "mine", "main", "48mp", Mode.model_validate({**HIGH, "zoom_from": 5}))
    assert (tmp_path / "custom" / "mine.json").read_bytes() == before


def test_a_saved_mode_is_loaded_back_and_the_rest_is_kept(tmp_path: Path) -> None:
    write_profile(tmp_path / "custom", "mine", {"main": LENS, "tele": LENS})
    path = save_mode(tmp_path, "mine", "main", "48mp", Mode.model_validate(HIGH))
    half = Mode(equivalent_focal_mm=52, source="x")
    save_mode(tmp_path, "mine", "main", "2x", half)
    profile = load_profile(tmp_path, "mine")
    assert (profile.name, profile.maker) == ("Mine", "Acme")
    assert profile.lenses["main"].modes == {"48mp": Mode.model_validate(HIGH), "2x": half}
    written = json.loads(path.read_text())["lenses"]
    assert written == {
        "main": with_modes({"48mp": HIGH, "2x": {"equivalent_focal_mm": 52, "source": "x"}}),
        "tele": LENS,
    }


def test_saving_an_existing_mode_replaces_it(tmp_path: Path) -> None:
    write_profile(tmp_path / "custom", "mine", {"main": with_modes({"48mp": HIGH})})
    other = Mode(resolution_px=(8000, 6000), source="x")
    save_mode(tmp_path, "mine", "main", "48mp", other)
    assert load_profile(tmp_path, "mine").lenses["main"].modes == {"48mp": other}


@pytest.mark.parametrize(
    ("slug", "lens", "mode", "fault"),
    [
        ("mine", "tele", "48mp", "has no lens 'tele'; it has main"),
        ("mine", "main", "12mp", "'12mp' is 8064 x 6048, which is 48.8 megapixels"),
        ("mine", "main", "48 MP", "String should match pattern"),
        ("ghost", "main", "48mp", "unknown profile 'ghost'"),
        ("phone_one", "main", "48mp", "built in profile; copy it with copy_profile"),
    ],
)
def test_a_mode_that_cannot_be_saved_changes_nothing(
    tmp_path: Path, builtin_dir: Path, slug: str, lens: str, mode: str, fault: str
) -> None:
    write_profile(builtin_dir, "phone_one")
    write_profile(tmp_path / "custom", "mine")
    before = (tmp_path / "custom" / "mine.json").read_bytes()
    with pytest.raises(ValueError, match=re.escape(fault)):
        save_mode(tmp_path, slug, lens, mode, Mode.model_validate(HIGH))
    assert (tmp_path / "custom" / "mine.json").read_bytes() == before
    assert [path.name for path in (tmp_path / "custom").iterdir()] == ["mine.json"]


def test_a_copy_holds_everything_and_can_be_extended(tmp_path: Path, builtin_dir: Path) -> None:
    write_profile(builtin_dir, "phone_one", {"main": with_modes({"48mp": HIGH}), "tele": LENS})
    path = copy_profile(tmp_path, "phone_one", "mine")
    assert path == tmp_path / "custom" / "mine.json"
    assert load_profile(tmp_path, "mine") == load_profile(tmp_path, "phone_one")
    save_mode(tmp_path, "mine", "tele", "48mp", Mode.model_validate(HIGH))
    assert load_profile(tmp_path, "mine").lenses["tele"].modes
    assert not load_profile(tmp_path, "phone_one").lenses["tele"].modes


@pytest.mark.parametrize(
    ("slug", "new", "fault"),
    [
        ("phone_one", "mine", "'mine' already exists"),
        ("mine", "phone_one", "'phone_one' already exists"),
        ("mine", "mine", "'mine' already exists"),
        ("ghost", "other", "unknown profile 'ghost'"),
        ("mine", "../x", "lowercase letters"),
    ],
)
def test_a_copy_never_replaces_a_profile(
    tmp_path: Path, builtin_dir: Path, slug: str, new: str, fault: str
) -> None:
    write_profile(builtin_dir, "phone_one")
    write_profile(tmp_path / "custom", "mine")
    with pytest.raises(ValueError, match=fault):
        copy_profile(tmp_path, slug, new)
    assert [path.name for path in (tmp_path / "custom").iterdir()] == ["mine.json"]


def test_a_custom_profile_cannot_take_a_built_in_name(tmp_path: Path, builtin_dir: Path) -> None:
    write_profile(builtin_dir, "phone_one")
    with pytest.raises(ValueError, match="built in profile; copy it with copy_profile"):
        save_profile(tmp_path, "phone_one", "main", Lens.model_validate(LENS))
    assert not (tmp_path / "custom").exists()


def test_a_custom_profile_wins_over_a_built_in_one_added_later(
    tmp_path: Path, builtin_dir: Path
) -> None:
    save_profile(tmp_path, "phone_one", "main", Lens.model_validate(LENS), name="Mine")
    write_profile(builtin_dir, "phone_one")
    assert load_profile(tmp_path, "phone_one").name == "Mine"
    listed = list_profiles(tmp_path)["profiles"]
    assert [(p["name"], p["custom"]) for p in listed] == [("Mine", True)]
    save_profile(tmp_path, "phone_one", "tele", Lens.model_validate(LENS))
    assert set(load_profile(tmp_path, "phone_one").lenses) == {"main", "tele"}


@pytest.mark.parametrize("slug", ["../escape", "a/b", "Mine", "", "has space", "x" * 60])
def test_a_slug_that_is_not_a_plain_name_is_rejected(tmp_path: Path, slug: str) -> None:
    with pytest.raises(ValueError, match="slug"):
        save_profile(tmp_path, slug, "main", Lens.model_validate(LENS))


@pytest.mark.parametrize("lens_name", ["../x", "Main", "", "two words"])
def test_a_lens_name_that_is_not_a_plain_name_is_rejected(tmp_path: Path, lens_name: str) -> None:
    with pytest.raises(ValueError, match="lens"):
        save_profile(tmp_path, "mine", lens_name, Lens.model_validate(LENS))
