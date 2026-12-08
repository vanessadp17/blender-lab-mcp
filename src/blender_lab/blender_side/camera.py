import math
from collections.abc import Sequence
from typing import Any

import bpy

Point = tuple[float, float, float]
PERCENT = 100


def create_camera(
    name: str,
    location_mm: Point,
    focal_length_mm: float,
    sensor_width_mm: float,
    resolution_px: tuple[int, int],
    target_name: str | None = None,
    look_at_mm: Point | None = None,
    frame_offset_pct: tuple[float, float] = (0, 0),
    f_number: float | None = None,
    focus_mm: float | None = None,
    profile: str | None = None,
    lens: str | None = None,
    **_options: object,
) -> dict[str, Any]:
    scene = bpy.context.scene
    unit = 1000 * scene.unit_settings.scale_length
    width_px, height_px = resolution_px
    sensor_height_mm = sensor_width_mm * height_px / width_px
    corners, target = _resolve_target(target_name, look_at_mm, unit)
    location = tuple(value / unit for value in location_mm)
    rotation = (
        _aim(location, target, focal_length_mm, sensor_width_mm, sensor_height_mm, frame_offset_pct)
        if target is not None
        else (0.0, 0.0, 0.0)
    )
    focus = _focus_distance(f_number, focus_mm, unit, location, target)

    obj = _new_camera(
        scene,
        name,
        (focal_length_mm, sensor_width_mm, sensor_height_mm),
        (location, rotation),
        (f_number, focus),
    )
    properties = _custom_properties(
        (width_px, height_px),
        (f_number, focus, unit),
        (profile, lens),
        (target, frame_offset_pct, target_name),
    )
    for key, value in properties.items():
        obj[key] = value
    scene.render.resolution_x = width_px
    scene.render.resolution_y = height_px
    scene.render.resolution_percentage = PERCENT
    scene.camera = obj
    bpy.context.view_layer.update()

    def project(point: Sequence[float]) -> tuple[float, float] | None:
        return _project(obj.matrix_world, point, focal_length_mm, sensor_width_mm, sensor_height_mm)

    bounds, in_frame = _frame_bounds([project(c) for c in corners])
    offset = project(target) if target is not None else None
    return _report(scene, obj, unit, (target, offset), (bounds, in_frame), focus)


def _new_camera(
    scene: Any,
    name: str,
    optics: tuple[float, float, float],
    pose: tuple[Any, Any],
    dof_settings: tuple[float | None, float | None],
) -> Any:
    data = bpy.data.cameras.new(name)
    data.lens, data.sensor_width, data.sensor_height = optics
    data.sensor_fit = "HORIZONTAL"
    f_number, focus = dof_settings
    if focus is not None and f_number is not None:
        dof: Any = data.dof
        dof.use_dof = True
        dof.aperture_fstop = f_number
        dof.focus_distance = focus
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler = pose
    return obj


def _report(
    scene: Any,
    obj: Any,
    unit: float,
    aim: tuple[Point | None, tuple[float, float] | None],
    framing: tuple[list[list[float]] | None, bool | None],
    focus: float | None,
) -> dict[str, Any]:
    data, target, offset = obj.data, aim[0], aim[1]
    dof: Any = data.dof
    return {
        "name": obj.name,
        "location_mm": [value * unit for value in obj.location],
        "focal_length_mm": data.lens,
        "sensor_width_mm": data.sensor_width,
        "sensor_height_mm": data.sensor_height,
        "resolution_px": [scene.render.resolution_x, scene.render.resolution_y],
        "fov_deg": [math.degrees(data.angle_x), math.degrees(data.angle_y)],
        "target_mm": _scaled(target, unit),
        "frame_offset_pct": list(offset) if offset is not None else None,
        "target_bounds_pct": framing[0],
        "target_fully_in_frame": framing[1],
        "f_number": dof.aperture_fstop if focus is not None else None,
        "focus_distance_mm": dof.focus_distance * unit if focus is not None else None,
    }


def _scaled(point: Point | None, unit: float) -> list[float] | None:
    return None if point is None else [value * unit for value in point]


def _custom_properties(
    resolution: tuple[int, int],
    focus_info: tuple[float | None, float | None, float],
    labels: tuple[str | None, str | None],
    aim: tuple[Point | None, tuple[float, float], str | None],
) -> dict[str, Any]:
    f_number, focus, unit = focus_info
    target, frame_offset_pct, target_name = aim
    properties: dict[str, Any] = {"resolution_px": list(resolution)}
    if focus is not None:
        properties |= {"f_number": f_number, "focus_distance_mm": focus * unit}
    properties |= {
        key: value
        for key, value in zip(("profile", "lens"), labels, strict=True)
        if value is not None
    }
    if target is not None:
        properties["target_mm"] = _scaled(target, unit)
        properties["frame_offset_pct"] = [float(value) for value in frame_offset_pct]
    if target_name is not None and target is not None:
        properties["target_name"] = target_name
    return properties


def _resolve_target(
    target_name: str | None, look_at_mm: Point | None, unit: float
) -> tuple[list[Point], Point | None]:
    if target_name is not None and look_at_mm is not None:
        raise ValueError("aim at one of target_name and look_at_mm, not both")
    if target_name is not None:
        target_obj = bpy.data.objects.get(target_name)
        if target_obj is None:
            raise ValueError(f"target object {target_name!r} does not exist")
        corners = _world_corners(target_obj)
        return corners, _centre(corners) if corners else None
    if look_at_mm is not None:
        return [], (look_at_mm[0] / unit, look_at_mm[1] / unit, look_at_mm[2] / unit)
    return [], None


def _focus_distance(
    f_number: float | None,
    focus_mm: float | None,
    unit: float,
    location: Point,
    target: Point | None,
) -> float | None:
    if f_number is None:
        return None
    if focus_mm is not None:
        return focus_mm / unit
    if target is not None:
        return math.dist(location, target)
    raise ValueError("an f_number needs something to focus on: aim at a target or set focus_mm")


def _frame_bounds(
    projected: Sequence[tuple[float, float] | None],
) -> tuple[list[list[float]] | None, bool | None]:
    if not projected:
        return None, None
    points = [p for p in projected if p is not None]
    in_frame = all(abs(p[0]) <= PERCENT and abs(p[1]) <= PERCENT for p in points)
    if len(points) != len(projected):
        return None, False
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return [[min(xs), min(ys)], [max(xs), max(ys)]], in_frame


def _world_corners(obj: Any) -> list[Point]:
    matrix = obj.matrix_world
    return [
        tuple(sum(matrix[i][j] * corner[j] for j in range(3)) + matrix[i][3] for i in range(3))
        for corner in obj.bound_box
    ]


def _centre(points: Sequence[Point]) -> Point:
    low = [min(p[i] for p in points) for i in range(3)]
    high = [max(p[i] for p in points) for i in range(3)]
    return ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, (low[2] + high[2]) / 2)


def _project(
    matrix: Any, point: Sequence[float], focal: float, sensor_w: float, sensor_h: float
) -> tuple[float, float] | None:
    # a rigid camera matrix inverts by transposing its rotation
    rel = [point[i] - matrix[i][3] for i in range(3)]
    x, y, z = (sum(matrix[j][i] * rel[j] for j in range(3)) for i in range(3))
    if z >= 0:
        return None
    return PERCENT * x / -z * focal / (sensor_w / 2), PERCENT * y / -z * focal / (sensor_h / 2)


def _aim(
    location: Point,
    target: Point,
    focal: float,
    sensor_w: float,
    sensor_h: float,
    offset_pct: tuple[float, float],
) -> Point:
    # zero roll: rotation is yaw about world z after a pitch about the camera x axis
    vx, vy, vz = (t - c for t, c in zip(target, location, strict=True))
    length = math.sqrt(vx * vx + vy * vy + vz * vz)
    if length == 0:
        raise ValueError("the camera is at the target")
    dx = offset_pct[0] / PERCENT * sensor_w / 2
    dy = offset_pct[1] / PERCENT * sensor_h / 2
    dz = -focal
    ratio = math.sqrt(dx * dx + dy * dy + dz * dz) * (vz / length) / math.hypot(dy, dz)
    if abs(ratio) > 1 + 1e-9:
        raise ValueError("this target and frame offset cannot be reached with a level horizon")
    pitch = math.asin(max(-1.0, min(1.0, ratio))) - math.atan2(dz, dy)
    ry = dy * math.cos(pitch) - dz * math.sin(pitch)
    yaw = math.atan2(vy, vx) - math.atan2(ry, dx)
    return pitch, 0.0, yaw
