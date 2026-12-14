from typing import Any

import pytest

from syren.shots import Circle, orbit

CENTRE = (1000.0, 2000.0, 400.0)


def locations(**overrides: Any) -> list[tuple[float, float, float]]:
    shape: dict[str, Any] = {"distance_mm": 3000, "height_mm": 1500, "count": 4} | overrides
    circle = Circle(CENTRE, **shape)
    return [
        shot.location_mm or (0, 0, 0) for shot in orbit("phone", circle, {"look_at_mm": CENTRE})
    ]


def test_a_full_circle_starts_in_front_and_turns_counterclockwise() -> None:
    assert locations() == [
        pytest.approx((1000, -1000, 1500)),
        pytest.approx((4000, 2000, 1500)),
        pytest.approx((1000, 5000, 1500)),
        pytest.approx((-2000, 2000, 1500)),
    ]


def test_a_full_circle_does_not_repeat_its_first_view() -> None:
    assert len(set(locations(count=8))) == 8


def test_an_arc_includes_both_ends() -> None:
    arc = locations(count=5, span_deg=180)
    assert arc[0] == pytest.approx((1000, -1000, 1500))
    assert arc[2] == pytest.approx((4000, 2000, 1500))
    assert arc[4] == pytest.approx((1000, 5000, 1500))


def test_the_start_angle_turns_the_whole_orbit() -> None:
    assert locations(count=1, start_deg=90) == [pytest.approx((4000, 2000, 1500))]


def test_the_distance_is_level_and_the_height_is_above_the_floor() -> None:
    for x, y, z in locations(count=7, height_mm=-200):
        assert ((x - CENTRE[0]) ** 2 + (y - CENTRE[1]) ** 2) ** 0.5 == pytest.approx(3000)
        assert z == -200


def test_positions_are_rounded_to_a_thousandth_of_a_millimetre() -> None:
    for point in locations(count=7):
        assert all(round(value, 3) == value for value in point)


def test_each_shot_aims_at_the_target_and_shares_the_given_fields() -> None:
    shots = orbit(
        "phone",
        Circle(CENTRE, 3000, 1500, 3),
        {"target_name": "chair"},
        shared={"profile": "pixel", "lens": "tele", "f_number": 2.8, "split": "val"},
    )
    for shot in shots:
        assert (shot.camera_name, shot.target_name) == ("phone", "chair")
        assert (shot.profile, shot.lens, shot.f_number, shot.split) == ("pixel", "tele", 2.8, "val")


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"count": 0}, "count must be from 1 to 1000"),
        ({"count": 1001}, "count must be from 1 to 1000"),
        ({"span_deg": 0}, "span_deg must be more than 0 and at most 360"),
        ({"span_deg": 361}, "span_deg must be more than 0 and at most 360"),
        ({"distance_mm": 0}, "distance_mm must be more than 0"),
    ],
)
def test_an_impossible_orbit_is_refused(overrides: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        locations(**overrides)


def test_a_shot_that_render_shots_would_refuse_is_refused_here() -> None:
    circle = Circle(CENTRE, 3000, 1500, 2)
    with pytest.raises(ValueError, match="a lens needs its profile"):
        orbit("phone", circle, {"look_at_mm": CENTRE}, shared={"lens": "tele"})
