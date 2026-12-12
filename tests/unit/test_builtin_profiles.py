from pathlib import Path

import pytest

import syren
from syren.profiles import BUILTIN_DIR, Profile, equivalent_focal_mm

FILES = sorted(BUILTIN_DIR.glob("*.json"))
SOURCES = Path(__file__).parents[2] / "src" / "syren" / "assets" / "camera_profiles"


def test_there_are_built_in_profiles() -> None:
    assert FILES


def test_built_in_profiles_are_part_of_the_package() -> None:
    assert BUILTIN_DIR.is_relative_to(Path(syren.__file__).parent)
    assert {path.name for path in FILES} == {path.name for path in SOURCES.glob("*.json")}


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_every_built_in_profile_is_valid_and_has_a_main_lens(path: Path) -> None:
    profile = Profile.model_validate_json(path.read_text(encoding="utf-8"))
    assert "main" in profile.lenses
    assert profile.name
    assert path.stem == path.stem.lower()


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_every_lens_names_a_web_source_and_is_a_plausible_camera(path: Path) -> None:
    profile = Profile.model_validate_json(path.read_text(encoding="utf-8"))
    for lens in profile.lenses.values():
        assert lens.source.startswith("EXIF of https://") or lens.source.startswith("https://")
        assert 1 <= lens.focal_length_mm <= 30
        assert 5 <= lens.equivalent_focal_mm <= 200
        assert 0.9 <= lens.f_number <= 6
        derived = equivalent_focal_mm(
            lens.focal_length_mm, lens.sensor_width_mm, lens.resolution_px
        )
        assert derived == pytest.approx(lens.equivalent_focal_mm, rel=0.05)
