from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from syren.optics import Camera, Crop, Frame, cropped, needs_frame, reframe

WIDE = {"aspect_ratio": (16, 9)}


def crop_of(value: Any) -> Any:
    return TypeAdapter(Crop).validate_python(value)


def camera(crop: Any = None, size: tuple[int, int] = (4032, 3024)) -> Camera:
    frame = Frame(sensor_width_mm=8, resolution_px=size, crop=crop)
    return Camera(frame=frame, profile="pixel", lens="main")


@pytest.mark.parametrize(
    ("crop", "size"),
    [
        ({"aspect_ratio": [16, 9]}, (4032, 2268)),
        ({"aspect_ratio": 16 / 9}, (4032, 2268)),
        ({"aspect_ratio": 1.7778}, (4032, 2268)),
        ({"aspect_ratio": 1.78}, (4032, 2265)),
        ({"aspect_ratio": 1}, (3024, 3024)),
        ({"aspect_ratio": [9, 16]}, (1701, 3024)),
        ({"aspect_ratio": [4, 3]}, (4032, 3024)),
        ({"size_px": [2016, 1512]}, (2016, 1512)),
        ({"size_px": [4032, 3024]}, (4032, 3024)),
    ],
)
def test_a_crop_cuts_the_frame_and_keeps_the_size_of_a_pixel(
    crop: Any, size: tuple[int, int]
) -> None:
    width, resolution = cropped(camera(crop).frame)
    assert resolution == size
    assert width / resolution[0] == pytest.approx(8 / 4032)


def test_a_frame_without_a_crop_stays_whole() -> None:
    assert cropped(camera().frame) == (8, (4032, 3024))


@pytest.mark.parametrize("size", [(5000, 1000), (1000, 4000)])
def test_a_size_that_does_not_fit_says_how_to_fix_it(size: tuple[int, int]) -> None:
    with pytest.raises(ValueError, match=r"larger than the 'tele' image, 4032 x 3024; .*\"none\""):
        cropped(camera({"size_px": size}).frame, "tele")


@pytest.mark.parametrize("ratio", [1e-9, 1e9])
def test_a_shape_that_leaves_no_pixels_is_refused(ratio: float) -> None:
    with pytest.raises(ValueError, match="leaves no pixels"):
        cropped(camera({"aspect_ratio": ratio}).frame)


@pytest.mark.parametrize(
    "value",
    [
        {"aspect_ratio": 0},
        {"aspect_ratio": -1},
        {"aspect_ratio": float("inf")},
        {"aspect_ratio": [16, 0]},
        {"aspect_ratio": [16]},
        {"size_px": [0, 10]},
        {"size_px": [10.5, 10]},
        {},
        "full",
    ],
)
def test_a_crop_with_bad_values_is_refused(value: Any) -> None:
    with pytest.raises(ValidationError):
        crop_of(value)


def test_two_crops_at_once_give_one_plain_error() -> None:
    with pytest.raises(ValidationError, match="aspect_ratio or size_px, not both") as caught:
        crop_of({"aspect_ratio": 1, "size_px": [10, 10]})
    assert caught.value.error_count() == 1


def test_a_crop_alone_keeps_the_profile_and_lens() -> None:
    fields, after = reframe({"crop": crop_of(WIDE)}, camera())
    assert fields == {
        "sensor_width_mm": 8,
        "resolution_px": (4032, 2268),
        "profile": "pixel",
        "lens": "main",
        "frame": {
            "sensor_width_mm": 8,
            "resolution_px": [4032, 3024],
            "crop": {"aspect_ratio": [16, 9]},
        },
    }
    assert (after.profile, after.lens) == ("pixel", "main")


def test_a_second_crop_starts_from_the_full_frame() -> None:
    fields, _ = reframe({"crop": crop_of({"aspect_ratio": 1})}, camera(WIDE))
    assert fields["resolution_px"] == (3024, 3024)


def test_none_brings_the_full_frame_back() -> None:
    fields, after = reframe({"crop": crop_of("none")}, camera(WIDE))
    assert fields["resolution_px"] == (4032, 3024)
    assert "frame" not in fields
    assert after.frame.crop is None


def test_a_shape_is_fitted_to_another_resolution() -> None:
    fields, _ = reframe({"resolution_px": (400, 300)}, camera(WIDE))
    assert fields["resolution_px"] == (400, 225)
    assert fields["sensor_width_mm"] == 8
    assert "profile" not in fields


def test_a_size_that_no_longer_fits_another_lens_is_an_error() -> None:
    lens = {"lens": "ultrawide", "sensor_width_mm": 5, "resolution_px": (400, 300)}
    with pytest.raises(ValueError, match="1000 x 1000 is larger than the 'ultrawide' image"):
        reframe(lens, camera({"size_px": (1000, 1000)}))


def test_fields_that_leave_the_frame_alone_are_sent_as_they_are() -> None:
    fields, after = reframe({"location_mm": (0, 0, 0)}, camera(WIDE))
    assert fields == {"location_mm": (0, 0, 0)}
    assert after == camera(WIDE)


def test_another_focal_length_drops_the_names_and_keeps_the_crop() -> None:
    fields, after = reframe({"focal_length_mm": 12}, camera(WIDE))
    assert fields == {"focal_length_mm": 12}
    assert (after.profile, after.lens, after.frame) == (None, None, camera(WIDE).frame)


@pytest.mark.parametrize(
    ("given", "needed"),
    [({"crop": "none"}, True), ({"sensor_width_mm": 5}, True), ({"focal_length_mm": 5}, False)],
)
def test_only_the_sensor_and_the_crop_need_the_full_frame(
    given: dict[str, Any], needed: bool
) -> None:
    assert needs_frame(given) is needed
