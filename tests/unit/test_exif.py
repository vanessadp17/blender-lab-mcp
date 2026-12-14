from pathlib import Path

import pytest
from PIL import Image

from syren.profiles import lens_from_exif

EXIF_IFD = 0x8769
FOCAL_LENGTH = 37386
FOCAL_LENGTH_35 = 41989
F_NUMBER = 33437


def photo(
    path: Path,
    size: tuple[int, int] = (4032, 3024),
    tags: dict[int, float] | None = None,
) -> Path:
    exif = Image.Exif()
    exif[EXIF_IFD] = (
        {FOCAL_LENGTH: 5.1, FOCAL_LENGTH_35: 26, F_NUMBER: 1.6} if tags is None else tags
    )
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
