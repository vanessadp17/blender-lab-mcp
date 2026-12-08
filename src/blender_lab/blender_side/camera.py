import math
from collections.abc import Sequence
from typing import Any

import bpy

Point = tuple[float, float, float]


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
    if target_name is not None and look_at_mm is not None:
        raise ValueError("aim at one of target_name and look_at_mm, not both")
    target_obj = None
    if target_name is not None:
        target_obj = bpy.data.objects.get(target_name)
        if target_obj is None:
            raise ValueError(f"target object {target_name!r} does not exist")
    location = tuple(value / unit for value in location_mm)
    corners = _world_corners(target_obj) if target_obj is not None else []
    target: Point | None = None
    if corners:
        target = _centre(corners)
    elif look_at_mm is not None:
        target = (look_at_mm[0] / unit, look_at_mm[1] / unit, look_at_mm[2] / unit)
    rotation = (
        _aim(location, target, focal_length_mm, sensor_width_mm, sensor_height_mm, frame_offset_pct)
        if target is not None
        else (0.0, 0.0, 0.0)
    )
    focus = None
    if f_number is not None:
        if focus_mm is not None:
            focus = focus_mm / unit
        elif target is not None:
            focus = math.dist(location, target)
        else:
            raise ValueError(
                "an f_number needs something to focus on: aim at a target or set focus_mm"
            )

    data = bpy.data.cameras.new(name)
    data.lens = focal_length_mm
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = sensor_width_mm
    data.sensor_height = sensor_height_mm
    dof: Any = data.dof
    if focus is not None and f_number is not None:
        dof.use_dof = True
        dof.aperture_fstop = f_number
        dof.focus_distance = focus
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    obj["resolution_px"] = [width_px, height_px]
    if focus is not None:
        obj["f_number"] = f_number
        obj["focus_distance_mm"] = focus * unit
    if profile is not None:
        obj["profile"] = profile
    if lens is not None:
        obj["lens"] = lens
    if target is not None:
        obj["target_mm"] = [value * unit for value in target]
        obj["frame_offset_pct"] = [float(value) for value in frame_offset_pct]
        if target_name is not None:
            obj["target_name"] = target_name
    scene.render.resolution_x = width_px
    scene.render.resolution_y = height_px
    scene.render.resolution_percentage = 100
    scene.camera = obj
    bpy.context.view_layer.update()

    def project(point: Sequence[float]) -> tuple[float, float] | None:
        return _project(obj.matrix_world, point, focal_length_mm, sensor_width_mm, sensor_height_mm)

    projected = [project(c) for c in corners]
    in_frame = None
    bounds = None
    if corners:
        in_frame = all(p is not None and abs(p[0]) <= 100 and abs(p[1]) <= 100 for p in projected)
        if all(p is not None for p in projected):
            xs = [p[0] for p in projected if p is not None]
            ys = [p[1] for p in projected if p is not None]
            bounds = [[min(xs), min(ys)], [max(xs), max(ys)]]
    offset = project(target) if target is not None else None
    return {
        "name": obj.name,
        "location_mm": [value * unit for value in obj.location],
        "focal_length_mm": data.lens,
        "sensor_width_mm": data.sensor_width,
        "sensor_height_mm": data.sensor_height,
        "resolution_px": [scene.render.resolution_x, scene.render.resolution_y],
        "fov_deg": [math.degrees(data.angle_x), math.degrees(data.angle_y)],
        "target_mm": [value * unit for value in target] if target is not None else None,
        "frame_offset_pct": list(offset) if offset is not None else None,
        "target_bounds_pct": bounds,
        "target_fully_in_frame": in_frame,
        "f_number": dof.aperture_fstop if focus is not None else None,
        "focus_distance_mm": dof.focus_distance * unit if focus is not None else None,
    }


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
    return 100 * x / -z * focal / (sensor_w / 2), 100 * y / -z * focal / (sensor_h / 2)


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
    dx = offset_pct[0] / 100 * sensor_w / 2
    dy = offset_pct[1] / 100 * sensor_h / 2
    dz = -focal
    ratio = math.sqrt(dx * dx + dy * dy + dz * dz) * (vz / length) / math.hypot(dy, dz)
    if abs(ratio) > 1 + 1e-9:
        raise ValueError("this target and frame offset cannot be reached with a level horizon")
    pitch = math.asin(max(-1.0, min(1.0, ratio))) - math.atan2(dz, dy)
    ry = dy * math.cos(pitch) - dz * math.sin(pitch)
    yaw = math.atan2(vy, vx) - math.atan2(ry, dx)
    return pitch, 0.0, yaw
