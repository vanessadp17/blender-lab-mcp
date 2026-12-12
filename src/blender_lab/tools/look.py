import math
from collections.abc import Sequence
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call
from blender_lab.tools import Mm, check_close

INSTRUCTIONS = """\
set_material colours a mesh object with one base colour given as sRGB hex, such as #C0392B, and
returns the colour read back from Blender. add_light adds a point or area light with power_w in
watts, or a sun with irradiance_w_m2 (about 1000 is bright daylight), in an optional hex colour.
An area light is a square of size_mm. Area and sun lights point straight down unless aimed at
target_name or look_at_mm; a point light shines every way. It returns the light read back."""

Hex = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]
Name = Annotated[str, Field(min_length=1)]
Finite = Annotated[float, Field(allow_inf_nan=False)]
Point = tuple[float, float, float]
DOWN = (0.0, 0.0, -1.0)
AREA_SIZE_MM = 1000.0
MODULE = "blender_lab.blender_side.look"
BYTE = 255
SRGB_KNEE = 0.04045
LINEAR_KNEE = 0.0031308


def srgb_to_linear(colour: str) -> tuple[float, float, float]:
    def channel(c: float) -> float:
        return c / 12.92 if c <= SRGB_KNEE else ((c + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(int(colour[i : i + 2], 16) / BYTE) for i in (1, 3, 5))
    return red, green, blue


def linear_to_hex(colour: Sequence[float]) -> str:
    def channel(c: float) -> int:
        c = min(max(c, 0.0), 1.0)
        srgb = c * 12.92 if c <= LINEAR_KNEE else 1.055 * c ** (1 / 2.4) - 0.055
        return round(srgb * BYTE)

    return "#" + "".join(f"{channel(c):02X}" for c in colour)


def _energy(kind: str, power_w: float | None, irradiance_w_m2: float | None) -> float:
    if kind == "sun":
        if irradiance_w_m2 is None or power_w is not None:
            raise ValueError("a sun takes irradiance_w_m2 and not power_w")
        return irradiance_w_m2
    if power_w is None or irradiance_w_m2 is not None:
        raise ValueError(f"a {kind} light takes power_w and not irradiance_w_m2")
    return power_w


def _size(kind: str, size_mm: float | None) -> dict[str, float]:
    if kind == "area":
        return {"size_mm": AREA_SIZE_MM if size_mm is None else size_mm}
    if size_mm is not None:
        raise ValueError("size_mm applies to area lights only")
    return {}


def _aim(
    kind: str, location_mm: Point, target_name: str | None, look_at_mm: Point | None
) -> dict[str, Any]:
    if target_name is None and look_at_mm is None:
        return {}
    if kind == "point":
        raise ValueError("a point light shines every way and cannot be aimed")
    if look_at_mm is None:
        return {"target_name": target_name}
    if target_name is not None:
        raise ValueError("aim at one of target_name and look_at_mm, not both")
    if tuple(look_at_mm) == tuple(location_mm):
        raise ValueError("a light cannot aim at its own location")
    return {"look_at_mm": tuple(look_at_mm)}


def _expected_direction(location_mm: Point, target_mm: Sequence[float] | None) -> list[float]:
    if target_mm is None:
        return list(DOWN)
    offset = [t - s for s, t in zip(location_mm, target_mm, strict=True)]
    length = math.hypot(*offset)
    return [value / length for value in offset]


def _verify_light(info: dict[str, Any], wanted: dict[str, Any], look_at_mm: Point | None) -> None:
    sent = [wanted["energy"], *wanted["location_mm"], *wanted["color_linear"]]
    held = [info["energy"], *info["location_mm"], *info["color_linear"]]
    if "size_mm" in wanted:
        sent, held = [*sent, wanted["size_mm"]], [*held, info["size_mm"]]
    check_close(held, sent, f"blender reports light {held} but {sent} was requested")
    if look_at_mm is not None:
        check_close(
            info["target_mm"],
            look_at_mm,
            f"blender aimed at {info['target_mm']} mm, not {look_at_mm}",
        )
    direction = _expected_direction(wanted["location_mm"], info["target_mm"])
    check_close(
        info["direction"],
        direction,
        f"blender points the light along {info['direction']} but {direction} was expected",
    )


def register(server: FastMCP, client: BlenderClient) -> None:
    @server.tool()
    def set_material(name: Name, base_color: Hex) -> dict[str, Any]:
        """Colour a mesh object with base_color, an sRGB hex string such as #C0392B.

        The object gets one material named after it, which replaces any it had; calling again
        updates that material. Returns the colour read back from Blender, as hex and linear RGB.
        """
        linear = srgb_to_linear(base_color)
        code = build_call(MODULE, "set_material", name=name, base_color_linear=linear)
        info = client.execute(code).result
        check_close(
            info["base_color_linear"],
            linear,
            f"blender reports colour {linear_to_hex(info['base_color_linear'])} but"
            f" {base_color.upper()} was requested",
        )
        return {**info, "base_color": linear_to_hex(info["base_color_linear"])}

    @server.tool()
    def add_light(
        name: Name,
        kind: Literal["point", "area", "sun"],
        location_mm: tuple[Finite, Finite, Finite] = (0, 0, 0),
        power_w: Mm | None = None,
        irradiance_w_m2: Mm | None = None,
        size_mm: Mm | None = None,
        color: Hex = "#FFFFFF",
        target_name: Name | None = None,
        look_at_mm: tuple[Finite, Finite, Finite] | None = None,
    ) -> dict[str, Any]:
        """Add a light at location_mm, in world space and millimetres.

        A point or area light takes power_w in watts; a sun takes irradiance_w_m2 instead, about
        1000 for bright daylight, and its location only matters for aiming. An area light is a
        square with sides of size_mm, 1000 by default. color is sRGB hex. Area and sun lights
        point straight down unless aimed at the bounding box centre of target_name or at the world
        point look_at_mm, at most one of them. Returns the light read back, with its direction.
        """
        wanted: dict[str, Any] = {
            "energy": _energy(kind, power_w, irradiance_w_m2),
            "location_mm": tuple(location_mm),
            "color_linear": srgb_to_linear(color),
            **_size(kind, size_mm),
        }
        aim = _aim(kind, location_mm, target_name, look_at_mm)
        code = build_call(MODULE, "add_light", name=name, kind=kind, **wanted, **aim)
        info = client.execute(code).result
        _verify_light(info, wanted, look_at_mm)
        return {**info, "color": linear_to_hex(info["color_linear"])}
