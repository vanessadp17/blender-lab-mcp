import math
from typing import Any

import bpy


def list_objects(**_options: object) -> dict[str, Any]:
    objects = sorted(bpy.context.scene.objects, key=lambda obj: obj.name)
    return {"objects": [_identity(obj) for obj in objects]}


def get_object(name: str, **_options: object) -> dict[str, Any]:
    obj: Any = bpy.data.objects.get(name)
    if obj is None:
        raise ValueError(f"object {name!r} does not exist")
    unit = _unit()
    return {
        **_identity(obj),
        "dimensions_mm": [value * unit for value in obj.dimensions],
        **_pose(obj, unit),
    }


def _unit() -> float:
    return 1000 * bpy.context.scene.unit_settings.scale_length


def _identity(obj: Any) -> dict[str, Any]:
    return {
        "name": obj.name,
        "type": obj.type,
        "parent_name": obj.parent.name if obj.parent else None,
        "label": obj.get("label"),
    }


def _pose(obj: Any, unit: float) -> dict[str, list[float]]:
    location, rotation, _scale = obj.matrix_world.decompose()
    return {
        "location_mm": [value * unit for value in location],
        "rotation_deg": [math.degrees(angle) for angle in rotation.to_euler("XYZ")],
    }
