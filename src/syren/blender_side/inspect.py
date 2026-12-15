import json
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


def list_cameras(**_options: object) -> dict[str, Any]:
    scene = bpy.context.scene
    unit = _unit()
    cameras = sorted(
        (obj for obj in scene.objects if obj.type == "CAMERA"), key=lambda obj: obj.name
    )
    return {"cameras": [_camera(scene, obj, unit) for obj in cameras]}


def _camera(scene: Any, obj: Any, unit: float) -> dict[str, Any]:
    data = obj.data
    size = obj.get("resolution_px") or (scene.render.resolution_x, scene.render.resolution_y)
    resolution = (int(size[0]), int(size[1]))
    return {
        "name": obj.name,
        "parent_name": obj.parent.name if obj.parent else None,
        **_pose(obj, unit),
        "focal_length_mm": data.lens,
        "sensor_width_mm": data.sensor_width,
        "sensor_height_mm": data.sensor_height,
        "resolution_px": list(resolution),
        "frame": _frame(obj, resolution),
        "fov_deg": [math.degrees(data.angle_x), math.degrees(data.angle_y)],
        "profile": obj.get("profile"),
        "lens": obj.get("lens"),
        "mode": obj.get("mode"),
        "zoom": obj.get("zoom"),
        "digital_zoom": obj.get("digital_zoom"),
        "f_number": obj.get("f_number"),
        "focus_distance_mm": obj.get("focus_distance_mm"),
        "target": _target(obj),
        "is_scene_camera": scene.camera == obj,
    }


def _frame(obj: Any, size: tuple[int, int]) -> dict[str, Any]:
    width = obj.data.sensor_width
    stored = json.loads(obj.get("frame", "{}"))
    # a sensor changed by hand no longer is a crop of the stored frame
    if stored and math.isclose(stored.pop("view_width_mm"), width, rel_tol=1e-4):
        return stored
    full = {"sensor_width_mm": width, "resolution_px": list(size)}
    return {**full, "portrait": False, "crop": None, "detail_width_px": None}


def _target(obj: Any) -> dict[str, Any] | None:
    if "target_mm" not in obj:
        return None
    return {
        "name": obj.get("target_name"),
        "point_mm": list(obj["target_mm"]),
        "frame_offset_pct": list(obj["frame_offset_pct"]),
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
