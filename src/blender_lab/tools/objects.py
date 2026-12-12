from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call
from blender_lab.tools import Mm, check_close

INSTRUCTIONS = """\
create_object builds a box or a cylinder at true size from millimetres, with its origin at the
centre of its base, and returns the size read back from Blender. move_object sets an object's
world position in millimetres and rotate_object its world rotation in degrees; children follow
their parent and both return the pose read back from Blender. delete_object removes one object
and keeps its children in place, or removes them too with with_children; it cannot be undone.
clear_scene removes every object, cameras and lights included, and keeps the scene settings; it
cannot be undone, so check list_objects first."""

Point = tuple[float, float, float]
Finite = Annotated[float, Field(allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1)]
MODULE = "blender_lab.blender_side.objects"
FULL_TURN = 360.0
ANGLE_TOL_DEG = 1e-3


def _same_angles(actual: list[float], expected: Point) -> bool:
    return all(
        abs((a - r + FULL_TURN / 2) % FULL_TURN - FULL_TURN / 2) <= ANGLE_TOL_DEG
        for a, r in zip(actual, expected, strict=True)
    )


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

    @server.tool()
    def move_object(name: Name, location_mm: tuple[Finite, Finite, Finite]) -> dict[str, Any]:
        """Move an object so its origin sits at location_mm, in world space and millimetres.

        Its rotation and size stay, and its children move with it. Returns the object read back.
        """
        code = build_call(MODULE, "move_object", name=name, location_mm=tuple(location_mm))
        info = client.execute(code).result
        check_close(
            info["location_mm"],
            location_mm,
            f"blender reports {info['location_mm']} mm but {list(location_mm)} mm was requested",
        )
        return info

    @server.tool()
    def rotate_object(name: Name, rotation_deg: tuple[Finite, Finite, Finite]) -> dict[str, Any]:
        """Set an object's world rotation to rotation_deg, XYZ Euler in degrees, about its origin.

        The rotation is absolute, not added. Its position and size stay, and its children turn
        with it. Returns the object read back.
        """
        code = build_call(MODULE, "rotate_object", name=name, rotation_deg=tuple(rotation_deg))
        info = client.execute(code).result
        if not _same_angles(info["rotation_deg"], rotation_deg):
            raise ValueError(
                f"blender reports {info['rotation_deg']} degrees but {list(rotation_deg)} was"
                " requested"
            )
        return info

    @server.tool()
    def delete_object(name: Name, with_children: bool = False) -> dict[str, Any]:
        """Delete an object. This cannot be undone.

        By default its direct children are unparented and stay where they are in the world. With
        with_children every descendant is deleted too. Returns the deleted and kept names.
        """
        code = build_call(MODULE, "delete_object", name=name, with_children=with_children)
        return client.execute(code).result

    @server.tool()
    def clear_scene() -> dict[str, Any]:
        """Remove every object in the scene, cameras and lights included. This cannot be undone.

        Scene settings such as unit scale, render resolution, engine and world stay. Check
        list_objects first. Returns the removed names and how many objects remain, which is 0.
        """
        info = client.execute(build_call(MODULE, "clear_scene")).result
        if info["remaining"]:
            raise ValueError(f"{info['remaining']} objects are still in the scene after clearing")
        return info
