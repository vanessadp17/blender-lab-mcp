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


WARM_LINEAR = list(srgb_to_linear("#FFD8A8"))


def lit(**changes: object) -> dict[str, object]:
    reply: dict[str, object] = {
        "name": "key",
        "kind": "area",
        "energy": 200.0,
        "color_linear": [1.0, 1.0, 1.0],
        "location_mm": [0.0, 0.0, 2500.0],
        "size_mm": 1000.0,
        "direction": [0.0, 0.0, -1.0],
        "target_mm": None,
    }
    return reply | changes


AREA: dict[str, object] = {
    "name": "key",
    "kind": "area",
    "location_mm": [0, 0, 2500],
    "power_w": 200,
}


def test_add_light_sends_power_and_the_default_area_size(tmp_path: Path) -> None:
    with FakeBlender(ok(lit())) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "add_light", **AREA)
    assert not failed
    assert data["color"] == "#FFFFFF"
    code = fake.requests[0]["code"]
    assert "def add_light" in code
    assert "'energy': 200.0" in code
    assert "'size_mm': 1000.0" in code
    assert "'kind': 'area'" in code


def test_add_light_sends_a_sun_irradiance_as_energy(tmp_path: Path) -> None:
    reply = lit(kind="sun", energy=1000.0, size_mm=None, location_mm=[0.0, 0.0, 0.0])
    with FakeBlender(ok(reply)) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "add_light",
            name="sun",
            kind="sun",
            irradiance_w_m2=1000,
        )
    assert not failed
    code = fake.requests[0]["code"]
    assert "'energy': 1000.0" in code
    assert "'size_mm':" not in code


def test_add_light_sends_a_colour_as_linear(tmp_path: Path) -> None:
    with FakeBlender(ok(lit(color_linear=WARM_LINEAR))) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "add_light", **AREA, color="#ffd8a8")
    assert not failed
    assert data["color"] == "#FFD8A8"
    assert f"'color_linear': ({WARM_LINEAR[0]!r}," in fake.requests[0]["code"]


def test_add_light_aims_at_a_point_and_checks_the_direction(tmp_path: Path) -> None:
    reply = lit(direction=[0.6, 0.0, -0.8], target_mm=[1500.0, 0.0, 500.0])
    with FakeBlender(ok(reply)) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "add_light", **AREA, look_at_mm=[1500, 0, 500]
        )
    assert not failed
    assert "'look_at_mm': (1500.0, 0.0, 500.0)" in fake.requests[0]["code"]


def test_add_light_aims_at_an_object_and_checks_the_direction(tmp_path: Path) -> None:
    reply = lit(direction=[0.0, -0.6, -0.8], target_mm=[0.0, -1500.0, 500.0])
    with FakeBlender(ok(reply)) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "add_light", **AREA, target_name="crate")
    assert not failed
    assert "'target_name': 'crate'" in fake.requests[0]["code"]


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "sun", "power_w": 200},
        {"kind": "sun", "power_w": None},
        {"kind": "point", "irradiance_w_m2": 5},
        {"kind": "area", "power_w": None},
        {"power_w": 0},
        {"kind": "point", "size_mm": 300},
        {"kind": "sun", "power_w": None, "irradiance_w_m2": 5, "size_mm": 300},
        {"kind": "point", "look_at_mm": [0, 0, 0]},
        {"kind": "point", "target_name": "crate"},
        {"look_at_mm": [0, 0, 0], "target_name": "crate"},
        {"look_at_mm": [0, 0, 2500]},
        {"kind": "spot"},
        {"color": "warm"},
        {"name": ""},
    ],
)
def test_add_light_rejects_bad_arguments_before_calling_blender(
    changes: dict[str, object], tmp_path: Path
) -> None:
    arguments = {key: value for key, value in (AREA | changes).items() if value is not None}
    with FakeBlender(ok(lit())) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "add_light", **arguments)
    assert failed
    assert fake.requests == []


@pytest.mark.parametrize(
    ("reply", "aim"),
    [
        (lit(energy=2.0), {}),
        (lit(location_mm=[0.0, 0.0, 2.5]), {}),
        (lit(size_mm=1.0), {}),
        (lit(color_linear=[1.0, 0.0, 0.0]), {}),
        (lit(direction=[0.0, 0.0, 1.0]), {}),
        (lit(direction=[0.0, 0.0, -1.0], target_mm=[1500.0, 0.0, 500.0]), {"target_name": "crate"}),
        (
            lit(direction=[0.0, 0.0, -1.0], target_mm=[0.0, 0.0, 0.0]),
            {"look_at_mm": [1500, 0, 500]},
        ),
    ],
)
def test_add_light_fails_when_blender_reports_something_else(
    reply: dict[str, object], aim: dict[str, object], tmp_path: Path
) -> None:
    with FakeBlender(ok(reply)) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "add_light", **AREA, **aim)
    assert failed
    assert len(fake.requests) == 1


def test_instructions_describe_add_light(tmp_path: Path) -> None:
    instructions = server_for(1, tmp_path).instructions or ""
    assert "add_light" in instructions
    assert "irradiance_w_m2" in instructions


def textures(tmp_path: Path) -> Path:
    folder = tmp_path / "assets" / "textures"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "oak.jpg").write_bytes(b"jpeg")
    return folder


def textured(path: Path, size_mm: float | None = 500.0) -> dict[str, object]:
    return {
        "name": "table",
        "material": "table",
        "base_color_linear": None,
        "texture": str(path),
        "texture_size_px": [1024, 1024],
        "texture_size_mm": size_mm,
    }


def test_set_material_sends_the_texture_and_its_real_size(tmp_path: Path) -> None:
    oak = (textures(tmp_path) / "oak.jpg").resolve()
    with FakeBlender(ok(textured(oak))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "set_material",
            name="table",
            texture="oak.jpg",
            texture_size_mm=500,
        )
    assert not failed
    assert data["texture_size_px"] == [1024, 1024]
    assert data["base_color"] is None
    code = fake.requests[0]["code"]
    assert f"'texture_path': {str(oak)!r}" in code
    assert "'texture_size_mm': 500.0" in code
    assert "'base_color_linear'" not in code


def test_set_material_sends_no_size_for_a_uv_texture(tmp_path: Path) -> None:
    oak = (textures(tmp_path) / "oak.jpg").resolve()
    with FakeBlender(ok(textured(oak, None))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "set_material", name="table", texture="oak.jpg"
        )
    assert not failed
    assert "'texture_size_mm'" not in fake.requests[0]["code"]


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"base_color": "#C0392B", "texture": "oak.jpg"},
        {"base_color": "#C0392B", "texture_size_mm": 500},
        {"texture": "oak.jpg", "texture_size_mm": 0},
        {"texture": "../oak.jpg"},
        {"texture": "missing.png"},
        {"texture": "oak.gif"},
    ],
)
def test_set_material_rejects_bad_texture_arguments_before_calling_blender(
    arguments: dict[str, object], tmp_path: Path
) -> None:
    folder = textures(tmp_path)
    (folder / "oak.gif").write_bytes(b"gif")
    (folder.parent / "oak.jpg").write_bytes(b"jpeg")
    with FakeBlender(ok(painted(RED_LINEAR))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "set_material", name="table", **arguments)
    assert failed
    assert fake.requests == []


@pytest.mark.parametrize(
    "changes",
    [{"texture": "/somewhere/else.jpg"}, {"texture_size_mm": 5.0}, {"texture_size_mm": None}],
)
def test_set_material_fails_when_blender_reports_another_texture(
    changes: dict[str, object], tmp_path: Path
) -> None:
    oak = (textures(tmp_path) / "oak.jpg").resolve()
    with FakeBlender(ok(textured(oak) | changes)) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "set_material",
            name="table",
            texture="oak.jpg",
            texture_size_mm=500,
        )
    assert failed
    assert len(fake.requests) == 1


def test_instructions_describe_textures(tmp_path: Path) -> None:
    instructions = server_for(1, tmp_path).instructions or ""
    assert "assets/textures" in instructions
    assert "texture_size_mm" in instructions
