from pathlib import Path

import pytest

import syren
from syren.profiles import BUILTIN_DIR, Profile

FILES = sorted(BUILTIN_DIR.glob("*.json"))
SOURCES = Path(__file__).parents[2] / "src" / "syren" / "builtin" / "camera_profiles"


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
        for source in (lens.source, *(mode.source for mode in lens.modes.values())):
            assert source.startswith(("EXIF of https://", "https://"))
        for focal in [point.focal_length_mm for point in lens.range or ()] or [lens.focal_at()]:
            assert 1 <= focal <= 30
            assert 0.9 <= lens.widest_at(focal) <= 6
            sizes = lens.sensor_sizes(focal)
            assert 5 <= sizes["equivalent_focal_mm"] <= 200
            assert 3 <= sizes["sensor_width_mm"] <= 14


def test_the_built_in_camera_zooms_as_its_spec_sheet_says() -> None:
    path = BUILTIN_DIR / "sony_rx100m5a.json"
    lens = Profile.model_validate_json(path.read_text(encoding="utf-8")).lenses["main"]
    for focal, equivalent, widest in ((8.8, 24, 1.8), (25.7, 70, 2.8)):
        assert lens.sensor_sizes(focal)["equivalent_focal_mm"] == pytest.approx(equivalent, abs=0.5)
        assert lens.widest_at(focal) == widest


@pytest.mark.parametrize(
    ("slug", "lens", "mode", "size_px"),
    [
        ("galaxy_s21", "tele", "64mp", (9248, 6936)),
        ("galaxy_s23", "main", "50mp", (8160, 6120)),
        ("galaxy_s24", "main", "50mp", (8160, 6120)),
        ("iphone_15", "main", "48mp", (8064, 6048)),
        ("iphone_15_pro", "main", "48mp", (8064, 6048)),
        ("iphone_16", "main", "48mp", (8064, 6048)),
        ("iphone_16_pro", "main", "48mp", (8064, 6048)),
        ("iphone_16_pro", "ultrawide", "48mp", (8064, 6048)),
        ("iphone_17", "main", "48mp", (8064, 6048)),
        ("iphone_17_pro", "main", "48mp", (8064, 6048)),
        ("iphone_17_pro", "ultrawide", "48mp", (8064, 6048)),
        ("iphone_17_pro", "tele", "48mp", (8064, 6048)),
    ],
)
def test_a_high_resolution_mode_shows_the_view_of_its_lens(
    slug: str, lens: str, mode: str, size_px: tuple[int, int]
) -> None:
    path = BUILTIN_DIR / f"{slug}.json"
    default = Profile.model_validate_json(path.read_text(encoding="utf-8")).lenses[lens]
    high = default.in_mode(default.modes[mode])
    assert high.resolution_px == size_px
    assert high.sensor_sizes() == pytest.approx(default.sensor_sizes())
