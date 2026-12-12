from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call
from blender_lab.config import Settings
from blender_lab.tools import Mm, check_close

INSTRUCTIONS = """\
create_object builds a box, cylinder, sphere or plane at true size from millimetres, with its
origin at the centre of its base, and returns the size read back from Blender. move_object sets
an object's world position in millimetres and rotate_object its world rotation in degrees;
children follow their parent and both return the pose read back from Blender. delete_object
removes one object and keeps its children in place, or removes them too with with_children; it
cannot be undone. clear_scene removes every object, cameras and lights included, and keeps the
scene settings; it cannot be undone, so check list_objects first. import_model reads an .obj,
.gltf or .glb file from assets/models/ in the user's blender-lab folder at true size: an obj must
give file_unit (m, cm or mm), glTF is always metres. Its parts stay separate under a new empty;
pass expected_size_mm to fail when the size read back is more than 1 % off."""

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


# blender-side builder, the size arguments it needs, and how many values size_mm holds
SHAPES: dict[str, tuple[str, tuple[str, ...], int | None]] = {
    "box": ("create_box", ("size_mm",), 3),
    "cylinder": ("create_cylinder", ("diameter_mm", "height_mm"), None),
    "sphere": ("create_sphere", ("diameter_mm",), None),
    "plane": ("create_plane", ("size_mm",), 2),
}


def _expected_size(shape: str, sizes: dict[str, Any]) -> list[float]:
    if shape in {"box", "plane"}:
        return [*sizes["size_mm"], 0.0][:3]
    diameter = sizes["diameter_mm"]
    return [diameter, diameter, sizes.get("height_mm", diameter)]


def _shape_call(
    shape: str, name: str, location_mm: Point, sizes: dict[str, Any], extra: dict[str, Any]
) -> tuple[str, list[float]]:
    function, needed, count = SHAPES[shape]
    given = {key: value for key, value in sizes.items() if value is not None}
    if set(given) != set(needed) or (count is not None and len(given["size_mm"]) != count):
        values = f" with {count} values" if count is not None else ""
        raise ValueError(f"a {shape} takes {' and '.join(needed)}{values} and nothing else")
    code = build_call(MODULE, function, name=name, location_mm=tuple(location_mm), **given, **extra)
    return code, _expected_size(shape, given)


UNIT_M = {"m": 1.0, "cm": 0.01, "mm": 0.001}
MODEL_FORMATS = {".obj": "obj", ".gltf": "gltf", ".glb": "gltf"}
SIZE_TOLERANCE = 0.01


def _model_path(models_dir: Path, path: str) -> Path:
    if Path(path).is_absolute():
        raise ValueError(f"give the path relative to {models_dir}, not {path!r}")
    resolved = (models_dir / path).resolve()
    if not resolved.is_relative_to(models_dir.resolve()):
        raise ValueError(f"{path!r} is outside {models_dir}")
    if resolved.suffix.lower() not in MODEL_FORMATS:
        raise ValueError(f"{path!r} is not one of {', '.join(MODEL_FORMATS)}")
    if not resolved.is_file():
        raise ValueError(f"there is no file {path!r} in {models_dir}")
    return resolved


def _unit_m(file_format: str, file_unit: str | None) -> float:
    if file_format == "obj" and file_unit is None:
        raise ValueError("an obj file has no unit of its own: give file_unit as m, cm or mm")
    if file_format == "gltf" and file_unit not in {None, "m"}:
        raise ValueError("a gltf file is always in metres: leave file_unit out or give m")
    return UNIT_M[file_unit or "m"]


def register(server: FastMCP, client: BlenderClient, settings: Settings) -> None:
    @server.tool()
    def create_object(
        name: str,
        size_mm: tuple[Mm, Mm, Mm] | tuple[Mm, Mm] | None = None,
        location_mm: tuple[float, float, float] = (0, 0, 0),
        shape: Literal["box", "cylinder", "sphere", "plane"] = "box",
        diameter_mm: Mm | None = None,
        height_mm: Mm | None = None,
        parent_name: str | None = None,
        label: Annotated[str, Field(min_length=1)] | None = None,
    ) -> dict[str, Any]:
        """Create a box, cylinder, sphere or plane at true size in millimetres.

        A box takes size_mm (x, y, z), a cylinder diameter_mm and height_mm, a sphere diameter_mm
        and a plane size_mm (x, y). The base centre sits at location_mm, in world space: the
        bottom of a sphere, and the middle of a plane, which lies flat. With parent_name the new
        object is parented to that existing object and does not move. label is stored as a custom
        property.
        """
        extra = {
            key: value
            for key, value in {"parent_name": parent_name, "label": label}.items()
            if value is not None
        }
        sizes = {"size_mm": size_mm, "diameter_mm": diameter_mm, "height_mm": height_mm}
        code, expected = _shape_call(shape, name, location_mm, sizes, extra)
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

    @server.tool()
    def import_model(
        name: Name,
        path: Name,
        location_mm: tuple[Finite, Finite, Finite] = (0, 0, 0),
        file_unit: Literal["m", "cm", "mm"] | None = None,
        expected_size_mm: tuple[Mm, Mm, Mm] | None = None,
        label: Name | None = None,
    ) -> dict[str, Any]:
        """Import an .obj, .gltf or .glb model from assets/models/ at its true size.

        path is relative to the models folder in the user's blender-lab folder. An obj has no
        unit of its own, so file_unit (m, cm or mm) is required; glTF is always metres. The
        parts stay separate objects with scale one, parented to a new empty named name whose
        location_mm is the base centre of the whole model. label goes on the empty and every
        part. Returns the size read back, overall and per part; with expected_size_mm (x, y, z)
        the import fails when any axis is more than 1 % off, which catches a wrong unit.
        """
        resolved = _model_path(settings.assets_dir / "models", path)
        file_format = MODEL_FORMATS[resolved.suffix.lower()]
        extra = {"label": label} if label is not None else {}
        code = build_call(
            MODULE,
            "import_model",
            name=name,
            path=str(resolved),
            file_format=file_format,
            unit_m=_unit_m(file_format, file_unit),
            location_mm=tuple(location_mm),
            **extra,
        )
        info = client.execute(code).result
        if expected_size_mm is not None:
            check_close(
                info["dimensions_mm"],
                expected_size_mm,
                f"blender reads the model as {info['dimensions_mm']} mm but"
                f" {list(expected_size_mm)} mm was expected; check file_unit",
                rel_tol=SIZE_TOLERANCE,
            )
        return {**info, "file_unit": file_unit or "m"}
