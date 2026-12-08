from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call
from blender_lab.tools import Mm, check_close

INSTRUCTIONS = """\
create_object builds a box or a cylinder at true size from millimetres, with its origin at the
centre of its base, and returns the size read back from Blender."""

Point = tuple[float, float, float]


def _box_call(
    name: str,
    size_mm: Point | None,
    location_mm: Point,
    diameter_mm: float | None,
    height_mm: float | None,
    extra: dict[str, Any],
) -> tuple[str, list[float]]:
    if size_mm is None or diameter_mm is not None or height_mm is not None:
        raise ValueError("a box takes size_mm and nothing else")
    code = build_call(
        "blender_lab.blender_side.objects",
        "create_box",
        name=name,
        size_mm=tuple(size_mm),
        location_mm=tuple(location_mm),
        **extra,
    )
    return code, list(size_mm)


def _cylinder_call(
    name: str,
    size_mm: Point | None,
    location_mm: Point,
    diameter_mm: float | None,
    height_mm: float | None,
    extra: dict[str, Any],
) -> tuple[str, list[float]]:
    if diameter_mm is None or height_mm is None or size_mm is not None:
        raise ValueError("a cylinder takes diameter_mm and height_mm and nothing else")
    code = build_call(
        "blender_lab.blender_side.objects",
        "create_cylinder",
        name=name,
        diameter_mm=diameter_mm,
        height_mm=height_mm,
        location_mm=tuple(location_mm),
        **extra,
    )
    return code, [diameter_mm, diameter_mm, height_mm]


def register(server: FastMCP, client: BlenderClient) -> None:
    @server.tool()
    def create_object(
        name: str,
        size_mm: tuple[Mm, Mm, Mm] | None = None,
        location_mm: tuple[float, float, float] = (0, 0, 0),
        shape: Literal["box", "cylinder"] = "box",
        diameter_mm: Mm | None = None,
        height_mm: Mm | None = None,
        parent_name: str | None = None,
        label: Annotated[str, Field(min_length=1)] | None = None,
    ) -> dict[str, Any]:
        """Create a box (size_mm x, y, z) or a cylinder (diameter_mm, height_mm) in millimetres.

        The base centre sits at location_mm, in world space. With parent_name the new object is
        parented to that existing object and does not move. label is stored as a custom property.
        """
        extra = {
            key: value
            for key, value in {"parent_name": parent_name, "label": label}.items()
            if value is not None
        }
        if shape == "box":
            code, expected = _box_call(name, size_mm, location_mm, diameter_mm, height_mm, extra)
        else:
            code, expected = _cylinder_call(
                name, size_mm, location_mm, diameter_mm, height_mm, extra
            )
        info = client.execute(code).result
        check_close(
            info["dimensions_mm"],
            expected,
            f"blender reports {info['dimensions_mm']} mm but {expected} mm was requested",
        )
        return info
