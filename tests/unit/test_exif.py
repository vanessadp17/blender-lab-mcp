from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from syren.profiles import (
    Lens,
    LensPoint,
    lens_from_exif,
    mode_from_exif,
    refuse_zoomed,
    save_profile,
)

EXIF_IFD = 0x8769
FOCAL_LENGTH = 37386
FOCAL_LENGTH_35 = 41989
F_NUMBER = 33437
DIGITAL_ZOOM = 41988
PLAIN: dict[int, float] = {FOCAL_LENGTH: 5.1, FOCAL_LENGTH_35: 26, F_NUMBER: 1.6}
LENS = Lens(
    focal_length_mm=5.1,
    equivalent_focal_mm=26,
    resolution_px=(4032, 3024),
    f_number=1.6,
    source="x",
)

ZOOM = Lens(
    range=[
        LensPoint(focal_length_mm=24, f_number=2.8),
        LensPoint(focal_length_mm=70, f_number=4),
    ],
    sensor_width_mm=36,
    resolution_px=(6000, 4000),
    source="x",
)


def photo(
    path: Path,
    size: tuple[int, int] = (4032, 3024),
    tags: dict[int, float] | None = None,
) -> Path:
    exif = Image.Exif()
    exif[EXIF_IFD] = PLAIN if tags is None else tags
    Image.new("RGB", size, (90, 120, 160)).save(path, exif=exif)
    return path


def test_the_lens_is_derived_from_the_exif_of_a_photo(tmp_path: Path) -> None:
    lens = lens_from_exif(photo(tmp_path / "p.jpg"))
    assert lens.focal_length_mm == pytest.approx(5.1)
    assert lens.equivalent_focal_mm == pytest.approx(26)
    assert lens.f_number == pytest.approx(1.6)
    assert lens.resolution_px == (4032, 3024)
    assert lens.sensor_width_mm is None
    assert lens.sensor_sizes()["sensor_width_mm"] == pytest.approx(6.79, abs=0.02)
    assert "p.jpg" in lens.source


def test_a_photo_stored_in_portrait_gives_a_landscape_resolution(tmp_path: Path) -> None:
    lens = lens_from_exif(photo(tmp_path / "p.jpg", size=(3024, 4032)))
    assert lens.resolution_px == (4032, 3024)
    assert lens.sensor_sizes()["sensor_width_mm"] == pytest.approx(6.79, abs=0.02)


def test_the_given_source_is_recorded(tmp_path: Path) -> None:
    lens = lens_from_exif(photo(tmp_path / "p.jpg"), source="my iPhone, 2026-12-01")
    assert lens.source == "my iPhone, 2026-12-01"


@pytest.mark.parametrize(
    ("tags", "missing"),
    [
        ({FOCAL_LENGTH_35: 26, F_NUMBER: 1.6}, "FocalLength"),
        ({FOCAL_LENGTH: 5.1, F_NUMBER: 1.6}, "FocalLengthIn35mmFilm"),
        ({FOCAL_LENGTH: 5.1, FOCAL_LENGTH_35: 26}, "FNumber"),
    ],
)
def test_a_photo_missing_a_needed_tag_names_it(
    tmp_path: Path, tags: dict[int, float], missing: str
) -> None:
    with pytest.raises(ValueError, match=missing):
        lens_from_exif(photo(tmp_path / "p.jpg", tags=tags))


def test_a_photo_without_exif_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "bare.jpg"
    Image.new("RGB", (64, 48)).save(path)
    with pytest.raises(ValueError, match="EXIF"):
        lens_from_exif(path)


def test_a_file_that_is_not_an_image_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "notes.jpg"
    path.write_text("not an image")
    with pytest.raises(ValueError, match="image"):
        lens_from_exif(path)


def test_a_missing_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"gone.jpg"):
        lens_from_exif(tmp_path / "gone.jpg")


def zoomed(path: Path, zoom: float, equivalent: float = 26, **size: Any) -> Path:
    return photo(path, tags={**PLAIN, FOCAL_LENGTH_35: equivalent, DIGITAL_ZOOM: zoom}, **size)


def test_a_photo_with_digital_zoom_is_not_a_lens(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="2x digital zoom; take it without zoom, or save it as a"):
        lens_from_exif(zoomed(tmp_path / "p.jpg", 2, 52))


@pytest.mark.parametrize("zoom", [0, 1, 1.002], ids=["none", "one", "what an iPhone writes"])
def test_a_photo_that_says_it_has_no_zoom_is_a_lens(tmp_path: Path, zoom: float) -> None:
    assert lens_from_exif(zoomed(tmp_path / "p.jpg", zoom)).equivalent_focal_mm == 26


def test_a_mode_with_more_pixels_takes_the_sensor_of_the_lens(tmp_path: Path) -> None:
    mode = mode_from_exif(photo(tmp_path / "p.jpg", size=(6048, 8064)), "main", LENS)
    assert mode.model_dump(exclude_none=True) == {
        "resolution_px": (8064, 6048),
        "source": "EXIF of p.jpg",
    }


@pytest.mark.parametrize(
    ("zoom", "equivalent"),
    [(2, 26), (2, 52), (0, 52), (1, 52)],
    ids=["zoom only", "zoom and equivalent", "equivalent only", "equivalent, zoom of 1"],
)
def test_a_zoom_is_counted_once_however_the_phone_writes_it(
    tmp_path: Path, zoom: float, equivalent: float
) -> None:
    mode = mode_from_exif(zoomed(tmp_path / "p.jpg", zoom, equivalent), "main", LENS, "mine")
    assert mode.equivalent_focal_mm == pytest.approx(52)
    assert mode.sensor_width_mm is None
    assert mode.source == "mine"


def test_a_photo_through_another_lens_is_not_a_mode_of_this_one(tmp_path: Path) -> None:
    path = photo(tmp_path / "p.jpg", tags={**PLAIN, FOCAL_LENGTH: 2.2})
    with pytest.raises(ValueError, match=r"a 2\.2 mm lens, and the lens 'main' is 5\.1 mm"):
        mode_from_exif(path, "main", LENS)


def test_a_phone_may_write_another_focal_length_after_an_update(tmp_path: Path) -> None:
    path = photo(tmp_path / "p.jpg", tags={**PLAIN, FOCAL_LENGTH: 5.17}, size=(6048, 8064))
    assert mode_from_exif(path, "main", LENS).resolution_px == (8064, 6048)


def test_an_ordinary_photo_is_not_a_mode(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="same size and view as the default photo of 'main'"):
        mode_from_exif(photo(tmp_path / "p.jpg"), "main", LENS)


def zoom_photo(path: Path, focal: float, equivalent: float) -> Path:
    tags = {FOCAL_LENGTH: focal, FOCAL_LENGTH_35: equivalent, F_NUMBER: 4}
    return photo(path, size=(3900, 2600), tags=tags)


def test_a_mode_of_a_zoom_lens_is_read_at_the_focal_length_of_the_photo(tmp_path: Path) -> None:
    cut = mode_from_exif(zoom_photo(tmp_path / "cut.jpg", 50, 77), "main", ZOOM)
    assert cut.sensor_width_mm == pytest.approx(36 * 50 / 77, abs=0.01)
    assert cut.equivalent_focal_mm is None
    whole = mode_from_exif(zoom_photo(tmp_path / "whole.jpg", 50, 50), "main", ZOOM)
    assert whole.sensor_width_mm is None
    assert whole.resolution_px == (3900, 2600)


def test_a_photo_outside_the_range_is_not_a_mode_of_a_zoom_lens(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="100 mm lens, and the lens 'main' is 24 to 70 mm"):
        mode_from_exif(zoom_photo(tmp_path / "p.jpg", 100, 100), "main", ZOOM)


@pytest.mark.parametrize(("focal", "equivalent"), [(50, 50), (200, 200)])
def test_another_lens_may_share_the_focal_lengths_of_a_zoom_lens(
    tmp_path: Path, focal: float, equivalent: float
) -> None:
    save_profile(tmp_path, "mine", "main", ZOOM)
    lens = lens_from_exif(zoom_photo(tmp_path / "p.jpg", focal, equivalent))
    refuse_zoomed(tmp_path, "mine", lens)


def test_a_cropped_photo_of_a_saved_zoom_lens_is_not_another_lens(tmp_path: Path) -> None:
    save_profile(tmp_path, "mine", "main", ZOOM)
    lens = lens_from_exif(zoom_photo(tmp_path / "p.jpg", 50, 77))
    with pytest.raises(ValueError, match="35mm equivalent of 77 and not 50"):
        refuse_zoomed(tmp_path, "mine", lens)
