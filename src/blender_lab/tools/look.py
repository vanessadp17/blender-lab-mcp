from collections.abc import Sequence
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call
from blender_lab.tools import check_close

INSTRUCTIONS = """\
set_material colours a mesh object with one base colour given as sRGB hex, such as #C0392B, and
returns the colour read back from Blender."""

Hex = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]
Name = Annotated[str, Field(min_length=1)]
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
