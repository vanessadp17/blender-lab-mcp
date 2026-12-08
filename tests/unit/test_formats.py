import pytest

from blender_lab.formats import FORMATS, ImageFormat, format_settings


def test_every_format_has_a_table_row() -> None:
    assert set(FORMATS) == set(ImageFormat)


def test_extensions_are_dotted_and_unique() -> None:
    extensions = [spec.extension for spec in FORMATS.values()]
    assert all(e.startswith(".") for e in extensions)
    assert len(set(extensions)) == len(extensions)


def test_png_and_jpeg_map_to_blenders_names() -> None:
    assert FORMATS[ImageFormat.PNG].blender_format == "PNG"
    assert FORMATS[ImageFormat.JPEG].blender_format == "JPEG"
    assert FORMATS[ImageFormat.JPEG].extension == ".jpg"


def test_jpeg_takes_a_quality() -> None:
    assert format_settings(ImageFormat.JPEG, {"quality": 90}) == {"quality": 90}


def test_an_option_left_unset_is_omitted() -> None:
    assert format_settings(ImageFormat.JPEG, {"quality": None}) == {}
    assert format_settings(ImageFormat.PNG, {}) == {}


def test_an_option_the_format_does_not_take_is_rejected() -> None:
    with pytest.raises(ValueError, match="quality"):
        format_settings(ImageFormat.PNG, {"quality": 90})


@pytest.mark.parametrize("quality", [0, 101, -5])
def test_an_option_outside_its_range_is_rejected(quality: int) -> None:
    with pytest.raises(ValueError, match="quality"):
        format_settings(ImageFormat.JPEG, {"quality": quality})
