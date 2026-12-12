from pathlib import Path

import pytest

from blender_lab.tools.look import linear_to_hex, srgb_to_linear
from tests.mcp_helpers import call, server_for
from tests.unit.fake_blender import FakeBlender, ok

RED_LINEAR = [srgb_to_linear("#C0392B")[i] for i in range(3)]


def painted(colour: list[float]) -> dict[str, object]:
    return {"name": "table", "material": "table", "base_color_linear": colour}


@pytest.mark.parametrize(
    ("hex_colour", "linear"),
    [
        ("#000000", (0, 0, 0)),
        ("#FFFFFF", (1, 1, 1)),
        ("#808080", (0.2158605, 0.2158605, 0.2158605)),
    ],
)
def test_srgb_hex_converts_to_linear(hex_colour: str, linear: tuple[float, ...]) -> None:
    assert srgb_to_linear(hex_colour) == pytest.approx(linear)


@pytest.mark.parametrize("hex_colour", ["#C0392B", "#0A0B0C", "#FFFFFF", "#000000"])
def test_linear_converts_back_to_the_same_hex(hex_colour: str) -> None:
    assert linear_to_hex(srgb_to_linear(hex_colour)) == hex_colour


def test_linear_out_of_range_is_clamped() -> None:
    assert linear_to_hex((-0.5, 2.0, 0.0)) == "#00FF00"


def test_set_material_sends_linear_colour_and_returns_hex(tmp_path: Path) -> None:
    with FakeBlender(ok(painted(RED_LINEAR))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path), "set_material", name="table", base_color="#c0392b"
        )
    assert not failed
    assert data["base_color"] == "#C0392B"
    assert data["material"] == "table"
    code = fake.requests[0]["code"]
    assert "def set_material" in code
    assert f"'base_color_linear': ({RED_LINEAR[0]!r}," in code


def test_set_material_fails_when_blender_reports_another_colour(tmp_path: Path) -> None:
    with FakeBlender(ok(painted([0.0, 0.0, 1.0]))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "set_material", name="table", base_color="#C0392B"
        )
    assert failed


@pytest.mark.parametrize("colour", ["C0392B", "#C0392", "#C0392BFF", "#GG0000", "red", ""])
def test_set_material_rejects_bad_hex_before_calling_blender(colour: str, tmp_path: Path) -> None:
    with FakeBlender(ok(painted(RED_LINEAR))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "set_material", name="table", base_color=colour
        )
    assert failed
    assert fake.requests == []


def test_set_material_rejects_an_empty_name(tmp_path: Path) -> None:
    with FakeBlender(ok(painted(RED_LINEAR))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "set_material", name="", base_color="#000000"
        )
    assert failed
    assert fake.requests == []


def test_instructions_describe_set_material(tmp_path: Path) -> None:
    instructions = server_for(1, tmp_path).instructions or ""
    assert "set_material" in instructions
