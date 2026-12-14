from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from syren.optics import (
    Camera,
    Crop,
    Frame,
    ProfileOptics,
    ZoomOptics,
    cropped,
    keep_zoom_lens,
    needs_frame,
    reframe,
    with_profile,
)
from tests.mcp_helpers import WITH_MODES, ZOOM_LENS, ZOOMING, write_phone

WIDE = {"aspect_ratio": (16, 9)}


def crop_of(value: Any) -> Any:
    return TypeAdapter(Crop).validate_python(value)


def camera(crop: Any = None, size: tuple[int, int] = (4032, 3024)) -> Camera:
    frame = Frame(sensor_width_mm=8, resolution_px=size, crop=crop)
    return Camera(focal_length_mm=6.9, frame=frame, profile="pixel", lens="main")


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
        cropped(camera({"size_px": size}).frame, {"lens": "tele"})


def test_a_size_that_does_not_fit_a_camera_without_a_profile_names_only_the_image() -> None:
    with pytest.raises(ValueError, match="larger than the image, 4032 x 3024"):
        cropped(camera({"size_px": (5000, 10)}).frame)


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
            "portrait": False,
            "crop": {"aspect_ratio": [16, 9]},
            "detail_width_px": None,
        },
    }
    assert (after.profile, after.lens) == ("pixel", "main")


def upright(crop: Any = None, size: tuple[int, int] = (4032, 3024)) -> Camera:
    return reframe({"portrait": True}, camera(crop, size))[1]


def test_portrait_swaps_the_sides_and_keeps_the_lens_and_the_full_frame() -> None:
    fields, after = reframe({"portrait": True}, camera())
    assert fields == {
        "sensor_width_mm": 6,
        "resolution_px": (3024, 4032),
        "profile": "pixel",
        "lens": "main",
        "frame": {
            "sensor_width_mm": 8,
            "resolution_px": [4032, 3024],
            "portrait": True,
            "crop": None,
            "detail_width_px": None,
        },
    }
    assert after.frame.portrait


def test_turning_back_gives_the_first_camera() -> None:
    fields, after = reframe({"portrait": False}, upright())
    assert (fields["sensor_width_mm"], fields["resolution_px"]) == (8, (4032, 3024))
    assert "frame" not in fields
    assert after == camera()


def test_turning_an_upright_camera_upright_changes_nothing() -> None:
    fields, after = reframe({"portrait": True}, upright())
    assert fields["resolution_px"] == (3024, 4032)
    assert after == upright()


@pytest.mark.parametrize("size", [(300, 400), (300, 300)])
def test_a_frame_that_is_not_wide_is_already_upright(size: tuple[int, int]) -> None:
    fields, _ = reframe({"portrait": True}, camera(size=size))
    assert (fields["sensor_width_mm"], fields["resolution_px"]) == (8, size)


def test_a_crop_comes_after_the_turn() -> None:
    fields, _ = reframe({"crop": crop_of({"aspect_ratio": [9, 16]})}, upright())
    assert fields["resolution_px"] == (2268, 4032)
    assert fields["sensor_width_mm"] == pytest.approx(8 * 2268 / 4032)
    fields, _ = reframe({"crop": crop_of({"size_px": [3000, 4000]})}, upright())
    assert fields["resolution_px"] == (3000, 4000)


def test_a_size_that_no_longer_fits_the_turned_frame_is_an_error() -> None:
    with pytest.raises(ValueError, match="4000 x 2000 is larger than the 'main' image, 3024 x 403"):
        reframe({"portrait": True}, camera({"size_px": (4000, 2000)}))


def test_another_lens_or_preview_stays_upright() -> None:
    lens = {"profile": "pixel", "lens": "tele", "sensor_width_mm": 4, "resolution_px": (400, 300)}
    fields, after = reframe(lens, upright())
    assert (fields["sensor_width_mm"], fields["resolution_px"]) == (3, (300, 400))
    assert after.frame.portrait
    fields, after = reframe({"resolution_px": (400, 300)}, upright())
    assert fields["resolution_px"] == (300, 400)
    assert after.lens == "main"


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


def test_a_size_that_no_longer_fits_another_lens_is_an_error() -> None:
    names = {"profile": "pixel", "lens": "ultrawide"}
    lens = {**names, "sensor_width_mm": 5, "resolution_px": (400, 300)}
    with pytest.raises(ValueError, match="1000 x 1000 is larger than the 'ultrawide' image"):
        reframe(lens, camera({"size_px": (1000, 1000)}))


def test_fields_that_leave_the_frame_alone_are_sent_as_they_are() -> None:
    fields, after = reframe({"location_mm": (0, 0, 0)}, camera(WIDE))
    assert fields == {"location_mm": (0, 0, 0)}
    assert after == camera(WIDE)


@pytest.mark.parametrize("given", [{"focal_length_mm": 12}, {"sensor_width_mm": 9}])
def test_another_focal_length_or_sensor_drops_the_names_and_keeps_the_crop(
    given: dict[str, Any],
) -> None:
    fields, after = reframe(given, camera(WIDE))
    assert fields.keys().isdisjoint({"profile", "lens"})
    assert fields["resolution_px"] == (4032, 2268)
    assert (after.profile, after.lens, after.frame.crop) == (None, None, crop_of(WIDE))


@pytest.mark.parametrize(
    "given",
    [
        {"focal_length_mm": 6.9000001},
        {"sensor_width_mm": 8},
        {"resolution_px": (400, 300)},
        {"resolution_px": (333, 250)},
        {"resolution_px": (8064, 6048)},
    ],
)
def test_the_same_optics_at_any_resolution_are_still_that_lens(given: dict[str, Any]) -> None:
    fields, after = reframe(given, camera())
    assert (fields["profile"], fields["lens"]) == ("pixel", "main")
    assert (after.profile, after.lens) == ("pixel", "main")


def test_a_rough_preview_can_go_back_to_the_full_resolution() -> None:
    _, preview = reframe({"resolution_px": (10, 7)}, camera())
    fields, _ = reframe({"resolution_px": (4032, 3024)}, preview)
    assert fields["profile"] == "pixel"


@pytest.mark.parametrize("held", [camera, upright])
def test_an_upright_size_through_a_profile_lens_points_to_portrait(held: Any) -> None:
    with pytest.raises(ValueError, match="756 x 1008 is not the shape") as info:
        reframe({"resolution_px": (756, 1008)}, held())
    assert "give resolution_px [1008, 756] with portrait=true" in str(info.value)
    assert "crop=" not in str(info.value)


@pytest.mark.parametrize("size", [(1920, 1080), (1080, 1920)])
def test_another_shape_through_a_profile_lens_points_to_crop(size: tuple[int, int]) -> None:
    with pytest.raises(ValueError, match="not the shape of the 'main' image, 4032 x 3024") as info:
        reframe({"resolution_px": size}, camera())
    assert f'crop={{"aspect_ratio": [{size[0]}, {size[1]}]}}' in str(info.value)


def test_a_camera_without_a_profile_may_take_any_shape() -> None:
    own = camera().model_copy(update={"profile": None, "lens": None})
    fields, _ = reframe({"resolution_px": (100, 100)}, own)
    assert fields["resolution_px"] == (100, 100)
    fields, _ = reframe({"resolution_px": (100, 100), "focal_length_mm": 12}, camera())
    assert fields["resolution_px"] == (100, 100)


@pytest.mark.parametrize(
    ("own", "named"),
    [
        ({}, True),
        ({"resolution_px": (64, 48)}, True),
        ({"focal_length_mm": 5.1}, True),
        ({"focal_length_mm": 7.0}, False),
        ({"sensor_width_mm": 9.0}, False),
    ],
)
def test_a_profile_lens_with_other_optics_is_not_named(
    tmp_path: Path, own: dict[str, Any], named: bool
) -> None:
    write_phone(tmp_path)
    fields = with_profile(tmp_path, ProfileOptics(profile="phone_one", **own))
    assert fields.items() >= own.items()
    assert fields["f_number"] == 1.6
    assert fields.get("profile") == ("phone_one" if named else None)
    assert fields.get("lens") == ("main" if named else None)


@pytest.mark.parametrize(
    ("own", "named"),
    [
        ({}, True),
        ({"resolution_px": (64, 48)}, True),
        ({"focal_length_mm": 7.0}, False),
    ],
)
def test_a_mode_is_named_beside_its_lens(tmp_path: Path, own: dict[str, Any], named: bool) -> None:
    write_phone(tmp_path, WITH_MODES)
    fields = with_profile(tmp_path, ProfileOptics(profile="phone_one", mode="2x", **own))
    assert fields["sensor_width_mm"] == 3.395
    assert fields["resolution_px"] == own.get("resolution_px", (4032, 3024))
    assert fields.get("mode") == ("2x" if named else None)
    assert fields.get("lens") == ("main" if named else None)


@pytest.mark.parametrize(
    ("zoom", "names", "sensor_width_mm", "detail"),
    [
        (1, {"lens": "main", "digital_zoom": 1}, 6.79, None),
        (1.5, {"lens": "main", "digital_zoom": 1.5}, 6.79 / 1.5, 2688),
        (2, {"lens": "main", "mode": "2x", "digital_zoom": 1}, 3.395, 2016),
        (3, {"lens": "main", "mode": "2x", "digital_zoom": 1.5}, 3.395 / 1.5, 1344),
        (5, {"lens": "tele", "digital_zoom": 1}, 4.8, None),
        (7, {"lens": "tele", "digital_zoom": 1.4}, 4.8 / 1.4, 2880),
    ],
)
def test_a_zoom_picks_the_lens_and_narrows_the_rest(
    tmp_path: Path,
    zoom: float,
    names: dict[str, Any],
    sensor_width_mm: float,
    detail: int | None,
) -> None:
    write_phone(tmp_path, ZOOMING, max_zoom=25)
    fields = with_profile(tmp_path, ZoomOptics(profile="phone_one", zoom=zoom))
    assert fields["sensor_width_mm"] == pytest.approx(sensor_width_mm)
    assert fields["resolution_px"] == (4032, 3024)
    assert fields["detail_width_px"] == detail
    assert fields["f_number"] == (2.8 if zoom >= 5 else 1.6)
    named = {key: fields.get(key) for key in ("profile", "lens", "mode", "zoom", "digital_zoom")}
    expected = {"profile": "phone_one", "mode": None, "zoom": zoom, **names}
    assert named == pytest.approx(expected)


def test_a_zoom_takes_a_preview_size_in_the_shape_of_its_lens(tmp_path: Path) -> None:
    write_phone(tmp_path, ZOOMING, max_zoom=25)
    small = ZoomOptics(profile="phone_one", zoom=7, resolution_px=(64, 48))
    fields = with_profile(tmp_path, small)
    assert (fields["resolution_px"], fields["zoom"]) == ((64, 48), 7)
    with pytest.raises(ValueError, match="not the shape of the 'tele' image"):
        with_profile(tmp_path, small.model_copy(update={"resolution_px": (1920, 1080)}))


def test_a_zoom_stays_with_a_crop_and_goes_with_another_focal_length() -> None:
    zoomed = camera().model_copy(update={"zoom": 7, "digital_zoom": 1.4})
    fields, after = reframe({"crop": crop_of(WIDE)}, zoomed)
    assert (fields["zoom"], fields["digital_zoom"]) == (7, 1.4)
    assert (after.zoom, after.digital_zoom) == (7, 1.4)
    fields, after = reframe({"focal_length_mm": 12}, zoomed)
    assert fields.keys().isdisjoint({"zoom", "digital_zoom"})
    assert (after.zoom, after.digital_zoom) == (None, None)


def test_a_lens_without_a_mode_names_none(tmp_path: Path) -> None:
    write_phone(tmp_path, WITH_MODES)
    assert "mode" not in with_profile(tmp_path, ProfileOptics(profile="phone_one"))


def zoom_camera(tmp_path: Path, **changes: Any) -> Camera:
    write_phone(tmp_path, {"main": ZOOM_LENS})
    frame = Frame(sensor_width_mm=36, resolution_px=(6000, 4000))
    camera = Camera(focal_length_mm=24, f_number=2.8, frame=frame, profile="phone_one", lens="main")
    return camera.model_copy(update=changes)


def zoom_to(tmp_path: Path, focal: float | None, f_number: float | None = None) -> dict[str, Any]:
    write_phone(tmp_path, {"main": ZOOM_LENS})
    optics = ProfileOptics(profile="phone_one", focal_length_mm=focal)
    return with_profile(tmp_path, optics, f_number)


@pytest.mark.parametrize(
    ("focal", "f_number", "expected"),
    [(None, None, (24, 2.8)), (70, None, (70, 4)), (50, 5.6, (50, 5.6)), (None, 8, (24, 8))],
)
def test_a_zoom_lens_keeps_its_name_at_every_focal_length(
    tmp_path: Path, focal: float | None, f_number: float | None, expected: tuple[float, float]
) -> None:
    fields = zoom_to(tmp_path, focal, f_number)
    assert (fields["focal_length_mm"], fields["f_number"]) == expected
    assert (fields["profile"], fields["lens"]) == ("phone_one", "main")


def test_a_zoom_lens_refuses_what_it_cannot_do_or_does_not_know(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="zooms from 24 to 70 mm, not to 100 mm"):
        zoom_to(tmp_path, 100, 8)
    with pytest.raises(ValueError, match="how wide it opens at 50 mm is not known; give f_number"):
        zoom_to(tmp_path, 50)


@pytest.mark.parametrize(
    ("now", "given", "f_number"),
    [
        (2.8, {"focal_length_mm": 70}, 4),
        (8, {"focal_length_mm": 70}, 8),
        (None, {"focal_length_mm": 70}, 4),
        (2.8, {"focal_length_mm": 50, "f_number": 5.6}, 5.6),
        (2.8, {"focal_length_mm": 70, "resolution_px": (600, 400)}, 4),
    ],
)
def test_an_edit_zooms_the_lens_the_camera_has(
    tmp_path: Path, now: float | None, given: dict[str, Any], f_number: float
) -> None:
    camera = zoom_camera(tmp_path, f_number=now)
    fields, after = reframe(keep_zoom_lens(tmp_path, given, camera), camera)
    assert fields["f_number"] == f_number
    assert (fields["profile"], fields["lens"]) == ("phone_one", "main")
    assert (after.profile, after.focal_length_mm) == ("phone_one", given["focal_length_mm"])
    assert after.f_number == f_number


def test_a_zoomed_mode_keeps_the_detail_of_its_part_of_the_sensor(tmp_path: Path) -> None:
    modes = {"dx": {"sensor_width_mm": 24, "source": "https://example.test/dx"}}
    write_phone(tmp_path, {"main": {**ZOOM_LENS, "modes": modes}})
    asked = with_profile(tmp_path, ProfileOptics(profile="phone_one", mode="dx"))
    whole = Frame(sensor_width_mm=24, resolution_px=(6000, 4000))
    _, camera = reframe(asked, Camera(focal_length_mm=24, frame=whole))
    given = {"focal_length_mm": 70}
    fields, after = reframe(keep_zoom_lens(tmp_path, given, camera), camera)
    assert (after.mode, after.frame.detail_width_px) == ("dx", 4000)
    assert fields["frame"]["detail_width_px"] == 4000


def test_an_edit_cannot_zoom_past_the_lens_or_guess_its_aperture(tmp_path: Path) -> None:
    camera = zoom_camera(tmp_path)
    with pytest.raises(ValueError, match="zooms from 24 to 70 mm, not to 100 mm"):
        keep_zoom_lens(tmp_path, {"focal_length_mm": 100}, camera)
    with pytest.raises(ValueError, match="give f_number"):
        keep_zoom_lens(tmp_path, {"focal_length_mm": 50}, camera)


@pytest.mark.parametrize(
    "given",
    [
        {"location_mm": (0, 0, 0)},
        {"f_number": 8},
        {"focal_length_mm": 100, "sensor_width_mm": 23.5},
        {"focal_length_mm": 100, "profile": "other", "lens": "tele"},
    ],
)
def test_an_edit_that_does_not_zoom_the_lens_is_left_alone(
    tmp_path: Path, given: dict[str, Any]
) -> None:
    assert keep_zoom_lens(tmp_path, given, zoom_camera(tmp_path)) == given


@pytest.mark.parametrize("change", [{"profile": None, "lens": None}, {"profile": "deleted"}])
def test_a_camera_without_a_known_lens_takes_any_focal_length(
    tmp_path: Path, change: dict[str, Any]
) -> None:
    given = {"focal_length_mm": 100}
    assert keep_zoom_lens(tmp_path, given, zoom_camera(tmp_path, **change)) == given


def test_another_focal_length_through_a_fixed_lens_is_left_to_the_frame(tmp_path: Path) -> None:
    camera = zoom_camera(tmp_path)
    write_phone(tmp_path)
    assert keep_zoom_lens(tmp_path, {"focal_length_mm": 9}, camera) == {"focal_length_mm": 9}


def test_the_aperture_of_a_camera_follows_its_edits(tmp_path: Path) -> None:
    _, after = reframe({"f_number": 8}, zoom_camera(tmp_path))
    assert after.f_number == 8
    _, after = reframe({"focal_length_mm": 50}, after)
    assert after.f_number == 8


def test_a_mode_gives_the_sensor_width_itself() -> None:
    with pytest.raises(ValidationError, match="a mode has its own sensor, so leave out"):
        ProfileOptics(profile="phone_one", mode="2x", sensor_width_mm=3)


def test_a_mode_stays_with_a_crop_and_goes_with_another_lens() -> None:
    high = camera().model_copy(update={"mode": "48mp"})
    fields, after = reframe({"crop": crop_of(WIDE)}, high)
    assert (fields["mode"], after.mode) == ("48mp", "48mp")
    names = {"profile": "pixel", "lens": "tele"}
    lens = {**names, "sensor_width_mm": 5, "resolution_px": (400, 300), "focal_length_mm": 12}
    fields, after = reframe(lens, high)
    assert "mode" not in fields
    assert after.mode is None


def through(tmp_path: Path, **optics: Any) -> tuple[dict[str, Any], Camera]:
    write_phone(tmp_path, WITH_MODES)
    given = with_profile(tmp_path, ProfileOptics(profile="phone_one", **optics))
    return reframe(given, camera())


@pytest.mark.parametrize(
    ("optics", "detail"),
    [
        ({}, None),
        ({"mode": "48mp"}, None),
        ({"mode": "2x"}, 4032),
        ({"mode": "2x", "resolution_px": (400, 300)}, 4032),
        ({"mode": "2x", "focal_length_mm": 7.0}, None),
        ({"sensor_width_mm": 3.0}, None),
    ],
)
def test_only_part_of_the_sensor_of_a_profile_has_a_detail_of_its_own(
    tmp_path: Path, optics: dict[str, Any], detail: int | None
) -> None:
    fields, after = through(tmp_path, **optics)
    assert after.frame.detail_width_px == detail
    assert "detail_width_px" not in fields
    assert ("frame" in fields) == (detail is not None)


def test_the_detail_stays_until_the_camera_is_another_one(tmp_path: Path) -> None:
    _, zoomed = through(tmp_path, mode="2x")
    for same in ({"crop": crop_of(WIDE)}, {"portrait": True}, {"resolution_px": (800, 600)}):
        fields, after = reframe(same, zoomed)
        assert after.frame.detail_width_px == 4032
        assert fields["frame"]["detail_width_px"] == 4032
    for other in ({"focal_length_mm": 9.0}, {"sensor_width_mm": 6.0}):
        fields, after = reframe(other, zoomed)
        assert after.frame.detail_width_px is None
        assert "frame" not in fields


def test_a_shape_or_crop_that_does_not_fit_a_mode_names_the_mode(tmp_path: Path) -> None:
    write_phone(tmp_path, WITH_MODES)
    given = ProfileOptics(profile="phone_one", mode="48mp", resolution_px=(1920, 1080))
    with pytest.raises(ValueError, match="shape of the 'main' 48mp image, 8064 x 6048"):
        with_profile(tmp_path, given)
    high = camera().model_copy(update={"mode": "48mp"})
    with pytest.raises(ValueError, match="larger than the 'main' 48mp image"):
        reframe({"crop": crop_of({"size_px": (9000, 10)})}, high)


def test_a_profile_lens_in_another_shape_is_refused(tmp_path: Path) -> None:
    write_phone(tmp_path)
    given = ProfileOptics(profile="phone_one", resolution_px=(1920, 1080))
    with pytest.raises(ValueError, match="1920 x 1080 is not the shape of the 'main' image"):
        with_profile(tmp_path, given)


@pytest.mark.parametrize(
    ("given", "needed"),
    [
        ({"crop": "none"}, True),
        ({"portrait": False}, True),
        ({"focal_length_mm": 5}, True),
        ({"f_number": 2}, False),
    ],
)
def test_only_optics_and_the_crop_need_the_camera_as_it_is(
    given: dict[str, Any], needed: bool
) -> None:
    assert needs_frame(given) is needed
