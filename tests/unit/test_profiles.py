import json
from pathlib import Path
from typing import Any

import pydantic
import pytest

from syren.profiles import (
    Lens,
    Profile,
    equivalent_focal_mm,
    list_profiles,
    load_lens,
    load_profile,
    save_profile,
)

LENS: dict[str, Any] = {
    "focal_length_mm": 5.1,
    "equivalent_focal_mm": 26,
    "sensor_width_mm": 6.79,
    "resolution_px": [4032, 3024],
    "f_number": 1.6,
    "sensor_width_from": "exif",
    "source": "https://example.test/exif",
}


def write_profile(folder: Path, slug: str, lenses: dict[str, Any] | None = None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    data = {"name": slug.title(), "maker": "Acme", "lenses": lenses or {"main": LENS}}
    (folder / f"{slug}.json").write_text(json.dumps(data))


def test_a_consistent_lens_is_accepted() -> None:
    lens = Lens.model_validate(LENS)
    assert lens.resolution_px == (4032, 3024)


def test_the_equivalent_focal_length_follows_from_the_sensor() -> None:
    assert equivalent_focal_mm(5.1, 6.79, (4032, 3024)) == pytest.approx(26, abs=0.1)


def test_a_lens_whose_equivalent_does_not_match_its_sensor_is_rejected() -> None:
    with pytest.raises(pydantic.ValidationError, match="equivalent"):
        Lens.model_validate({**LENS, "equivalent_focal_mm": 52})


@pytest.mark.parametrize(
    "change",
    [
        {"focal_length_mm": 0},
        {"sensor_width_mm": -1},
        {"f_number": 0},
        {"resolution_px": [0, 3024]},
        {"resolution_px": [4032]},
        {"sensor_width_from": "guess"},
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
    with pytest.raises(ValueError, match="is not a valid profile") as listing:
        list_profiles(tmp_path)
    with pytest.raises(ValueError, match="is not a valid profile") as save:
        save_profile(tmp_path, "mine", "wide", Lens.model_validate(LENS))
    for caught in (load, listing, save):
        text = str(caught.value)
        assert text.startswith(path)
        assert "lenses.main.f_number: Input should be greater than 0" in text
        assert "lenses.tele.colour: Extra inputs are not permitted" in text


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
    listed = {entry["slug"]: entry for entry in list_profiles(tmp_path)}
    assert listed["phone_one"]["custom"] is False
    assert listed["mine"]["custom"] is True
    assert listed["mine"]["lenses"] == ["main", "tele"]


def test_a_missing_profiles_folder_lists_nothing(tmp_path: Path) -> None:
    assert list_profiles(tmp_path / "nowhere") == []


def test_a_saved_profile_is_loaded_back_from_the_custom_folder(tmp_path: Path) -> None:
    path = save_profile(tmp_path, "mine", "main", Lens.model_validate(LENS), name="My phone")
    assert path == tmp_path / "custom" / "mine.json"
    profile = load_profile(tmp_path, "mine")
    assert profile.name == "My phone"
    assert profile.maker == "custom"
    assert profile.lenses["main"] == Lens.model_validate(LENS)


def test_saving_a_second_lens_keeps_the_first(tmp_path: Path) -> None:
    save_profile(tmp_path, "mine", "main", Lens.model_validate(LENS))
    save_profile(tmp_path, "mine", "tele", Lens.model_validate({**LENS, "f_number": 2.8}))
    assert set(load_profile(tmp_path, "mine").lenses) == {"main", "tele"}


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
    assert [(p["name"], p["custom"]) for p in list_profiles(tmp_path)] == [("Mine", True)]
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
