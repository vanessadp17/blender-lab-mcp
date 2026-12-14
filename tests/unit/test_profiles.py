import json
from pathlib import Path
from typing import Any

import pydantic
import pytest

from syren.profiles import (
    Lens,
    Profile,
    list_profiles,
    load_lens,
    load_profile,
    save_profile,
)

LENS: dict[str, Any] = {
    "focal_length_mm": 5.1,
    "equivalent_focal_mm": 26,
    "resolution_px": [4032, 3024],
    "f_number": 1.6,
    "source": "https://example.test/exif",
}
TYPED = {**LENS, "equivalent_focal_mm": None, "sensor_width_mm": 6.79}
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


def test_a_profile_needs_at_least_one_lens() -> None:
    with pytest.raises(pydantic.ValidationError):
        Profile.model_validate({"name": "Empty", "maker": "Acme", "lenses": {}})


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
    write_profile(tmp_path / "custom", "mine", {"main": LENS, "tele": LENS})
    listed = {entry["slug"]: entry for entry in list_profiles(tmp_path)["profiles"]}
    assert listed["phone_one"]["custom"] is False
    assert listed["mine"]["custom"] is True
    assert listed["mine"]["lenses"] == ["main", "tele"]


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


def test_a_custom_profile_cannot_take_a_built_in_name(tmp_path: Path, builtin_dir: Path) -> None:
    write_profile(builtin_dir, "phone_one")
    with pytest.raises(ValueError, match="built in"):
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
