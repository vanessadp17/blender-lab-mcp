import json
import math
from collections.abc import Sequence
from typing import Any

import bpy

Point = tuple[float, float, float]
PERCENT = 100
NAMES = ("profile", "lens", "mode", "zoom", "digital_zoom")
POSE_KEYS = (
    "resolution_px",
    "f_number",
    "focus_distance_mm",
    *NAMES,
    "frame",
    "target_mm",
    "frame_offset_pct",
    "target_name",
)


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
    mode: str | None = None,
    zoom: float | None = None,
    digital_zoom: float | None = None,
    parent_name: str | None = None,
    frame: dict[str, Any] | None = None,
    **_options: object,
) -> dict[str, Any]:
    scene = bpy.context.scene
    parent = _find_parent(parent_name)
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
    _adopt(obj, parent)
    properties = _custom_properties(
        (width_px, height_px),
        (f_number, focus, unit),
        (profile, lens, mode, zoom, digital_zoom, _stored_frame(frame, sensor_width_mm)),
        (target, frame_offset_pct, target_name),
    )
    for key, value in properties.items():
        obj[key] = value
    scene.render.resolution_x = width_px
    scene.render.resolution_y = height_px
    scene.render.resolution_percentage = PERCENT
    scene.camera = obj
    bpy.context.view_layer.update()
    return _report(obj, unit, corners, target, focus)


def pose_camera(
    name: str,
    location_mm: Point | None = None,
    target_name: str | None = None,
    look_at_mm: Point | None = None,
    frame_offset_pct: tuple[float, float] | None = None,
    rotation_deg: Point | None = None,
    focal_length_mm: float | None = None,
    sensor_width_mm: float | None = None,
    resolution_px: tuple[int, int] | None = None,
    f_number: float | None = None,
    focus_mm: float | None = None,
    profile: str | None = None,
    lens: str | None = None,
    mode: str | None = None,
    zoom: float | None = None,
    digital_zoom: float | None = None,
    parent_name: str | None = None,
    frame: dict[str, Any] | None = None,
    **_options: object,
) -> dict[str, Any]:
    if rotation_deg is not None and (target_name, look_at_mm, frame_offset_pct) != (None,) * 3:
        raise ValueError("aim with rotation_deg or with a target and frame_offset_pct, not both")
    obj = _find_camera(name)
    parent = _pose_parent(obj, parent_name)
    bpy.context.view_layer.update()
    unit = 1000 * bpy.context.scene.unit_settings.scale_length
    previous = _camera_state(obj)
    optics, resolution = _pose_optics(obj, focal_length_mm, sensor_width_mm, resolution_px)
    world_location, world_rotation = _world_pose(obj)
    location = world_location if location_mm is None else _to_blender_units(location_mm, unit)
    corners, target, kept_name, offset = (
        _pose_aim(obj, (target_name, look_at_mm), frame_offset_pct, unit)
        if rotation_deg is None
        else ([], None, None, (0.0, 0.0))
    )
    rotation = (
        _pose_rotation(world_rotation, rotation_deg)
        if target is None
        else _aim(location, target, *optics, offset)
    )
    f_number = obj.get("f_number") if f_number is None else f_number
    if focus_mm is None and target is None:
        focus_mm = obj.get("focus_distance_mm")
    focus = _focus_distance(f_number, focus_mm, unit, location, target)
    # another focal length leaves the sensor and its crop as they are
    new_frame = (sensor_width_mm, resolution_px) != (None, None)
    new_optics = new_frame or focal_length_mm is not None
    given = (profile, lens, mode, zoom, digital_zoom)
    names = given if new_optics else tuple(obj.get(key) for key in NAMES)
    stored = _stored_frame(frame, optics[1]) if new_frame else obj.get("frame")

    _set_optics(obj.data, optics, (f_number, focus))
    if parent_name is not None:
        _adopt(obj, parent)
    _set_world_pose(obj, location, rotation)
    properties = _custom_properties(
        resolution, (f_number, focus, unit), (*names, stored), (target, offset, kept_name)
    )
    _replace_properties(obj, properties)
    bpy.context.view_layer.update()
    return {**_report(obj, unit, corners, target, focus), "previous": previous}


def restore_camera(name: str, state: dict[str, Any], **_options: object) -> dict[str, Any]:
    obj = _find_camera(name)
    data = obj.data
    dof: Any = data.dof
    _adopt(obj, bpy.data.objects.get(state["parent"] or ""))
    _set_world_pose(obj, state["location"], state["rotation"])
    data.lens, data.sensor_width, data.sensor_height = state["optics"]
    dof.use_dof, dof.aperture_fstop, dof.focus_distance = state["dof"]
    _replace_properties(obj, state["properties"])
    bpy.context.view_layer.update()
    return {"name": obj.name}


def check_cameras(
    cameras: list[str],
    targets: list[str],
    parents: list[list[str]] | None = None,
    **_options: object,
) -> dict[str, Any]:
    problems: list[str] = []
    for name in cameras:
        try:
            _find_camera(name)
        except ValueError as exc:
            problems.append(str(exc))
    problems += [
        f"target object {name!r} does not exist"
        for name in targets
        if bpy.data.objects.get(name) is None
    ]
    for camera_name, parent_name in parents or []:
        obj = bpy.data.objects.get(camera_name)
        try:
            if obj is None or obj.type != "CAMERA":
                _find_parent(parent_name)
            else:
                _pose_parent(obj, parent_name)
        except ValueError as exc:
            problems.append(str(exc))
    found = {name: bpy.data.objects.get(name) for name in cameras}
    return {
        "problems": list(dict.fromkeys(problems)),
        "cameras": {
            name: {
                "focal_length_mm": obj.data.lens,
                "frame": _frame(obj),
                "f_number": obj.get("f_number"),
                **{key: obj.get(key) for key in NAMES},
            }
            for name, obj in found.items()
            if obj is not None and obj.type == "CAMERA"
        },
    }


def target_centre(target_name: str, **_options: object) -> dict[str, Any]:
    unit = 1000 * bpy.context.scene.unit_settings.scale_length
    _corners, centre = _resolve_target(target_name, None, unit)
    return {"centre_mm": _scaled(centre, unit)}


def _stored_frame(frame: dict[str, Any] | None, view_width_mm: float) -> str | None:
    return None if frame is None else json.dumps({**frame, "view_width_mm": view_width_mm})


def _frame(obj: Any) -> dict[str, Any]:
    width = obj.data.sensor_width
    stored = json.loads(obj.get("frame", "{}"))
    # a sensor changed by hand no longer is a crop of the stored frame
    if stored and math.isclose(stored.pop("view_width_mm"), width, rel_tol=1e-4):
        return stored
    full = {"sensor_width_mm": width, "resolution_px": list(_size(obj))}
    return {**full, "portrait": False, "crop": None, "detail_width_px": None}


def _size(obj: Any) -> tuple[int, int]:
    render = bpy.context.scene.render
    size = obj.get("resolution_px") or (render.resolution_x, render.resolution_y)
    return int(size[0]), int(size[1])


def _find_camera(name: str) -> Any:
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise ValueError(f"camera {name!r} does not exist")
    if obj.type != "CAMERA":
        raise ValueError(f"{name!r} is not a camera")
    return obj


def _camera_state(obj: Any) -> dict[str, Any]:
    data = obj.data
    dof: Any = data.dof
    return {
        "parent": obj.parent.name if obj.parent else None,
        "location": list(_world_pose(obj)[0]),
        "rotation": list(_world_pose(obj)[1]),
        "optics": [data.lens, data.sensor_width, data.sensor_height],
        "dof": [dof.use_dof, dof.aperture_fstop, dof.focus_distance],
        "properties": {key: _plain(obj[key]) for key in POSE_KEYS if key in obj},
    }


def _plain(value: Any) -> Any:
    return value.to_list() if hasattr(value, "to_list") else value


def _replace_properties(obj: Any, properties: dict[str, Any]) -> None:
    for key in POSE_KEYS:
        if key in obj:
            del obj[key]
    for key, value in properties.items():
        obj[key] = value


def _to_blender_units(point_mm: Sequence[float], unit: float) -> Point:
    return (point_mm[0] / unit, point_mm[1] / unit, point_mm[2] / unit)


def _find_parent(parent_name: str | None) -> Any:
    if not parent_name:
        return None
    parent = bpy.data.objects.get(parent_name)
    if parent is None:
        raise ValueError(f"parent object {parent_name!r} does not exist")
    return parent


def _pose_parent(obj: Any, parent_name: str | None) -> Any:
    parent = _find_parent(parent_name)
    if parent is None:
        return None
    if parent == obj:
        raise ValueError(f"camera {obj.name!r} cannot be parented to itself")
    if parent in obj.children_recursive:
        raise ValueError(f"parent object {parent.name!r} is a child of {obj.name!r}")
    return parent


def _adopt(obj: Any, parent: Any) -> None:
    if obj.parent is None and parent is None:
        return
    bpy.context.view_layer.update()
    world = obj.matrix_world.copy()
    obj.parent = parent
    if parent is not None:
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    obj.matrix_world = world


def _world_pose(obj: Any) -> tuple[Point, Point]:
    if obj.parent is None:
        return tuple(obj.location), tuple(obj.rotation_euler)
    location, rotation, _scale = obj.matrix_world.decompose()
    euler = rotation.to_euler("XYZ")
    return (location.x, location.y, location.z), (euler.x, euler.y, euler.z)


def _set_world_pose(obj: Any, location: Sequence[float], rotation: Sequence[float]) -> None:
    if obj.parent is None:
        obj.location, obj.rotation_euler = tuple(location), tuple(rotation)
        return
    _location, quaternion, scale = obj.matrix_world.decompose()
    euler = quaternion.to_euler("XYZ")
    euler.x, euler.y, euler.z = rotation
    turn = euler.to_matrix()
    matrix = obj.matrix_world.copy()
    for row in range(3):
        for col in range(3):
            matrix[row][col] = turn[row][col] * scale[col]
    matrix.translation = tuple(location)
    obj.matrix_world = matrix


def _pose_rotation(world_rotation: Point, rotation_deg: Point | None) -> Point:
    if rotation_deg is None:
        return world_rotation
    return (
        math.radians(rotation_deg[0]),
        math.radians(rotation_deg[1]),
        math.radians(rotation_deg[2]),
    )


def _pose_optics(
    obj: Any,
    focal_length_mm: float | None,
    sensor_width_mm: float | None,
    resolution_px: tuple[int, int] | None,
) -> tuple[tuple[float, float, float], tuple[int, int]]:
    data = obj.data
    focal = data.lens if focal_length_mm is None else focal_length_mm
    sensor_w = data.sensor_width if sensor_width_mm is None else sensor_width_mm
    resolution = resolution_px or _size(obj)
    return (focal, sensor_w, sensor_w * resolution[1] / resolution[0]), resolution


def _pose_aim(
    obj: Any,
    aim: tuple[str | None, Point | None],
    frame_offset_pct: tuple[float, float] | None,
    unit: float,
) -> tuple[list[Point], Point | None, str | None, tuple[float, float]]:
    target_name, look_at_mm = aim
    if target_name is None and look_at_mm is None:
        stored = obj.get("target_name")
        if stored is not None and stored in bpy.data.objects:
            target_name = stored
        elif "target_mm" in obj:
            look_at_mm = tuple(obj["target_mm"])
        elif frame_offset_pct is not None:
            raise ValueError(f"camera {obj.name!r} has no target to place at frame_offset_pct")
    if frame_offset_pct is None:
        frame_offset_pct = tuple(obj.get("frame_offset_pct", (0.0, 0.0)))
    corners, target = _resolve_target(target_name, look_at_mm, unit)
    return corners, target, target_name, (frame_offset_pct[0], frame_offset_pct[1])


def _new_camera(
    scene: Any,
    name: str,
    optics: tuple[float, float, float],
    pose: tuple[Any, Any],
    dof_settings: tuple[float | None, float | None],
) -> Any:
    data = bpy.data.cameras.new(name)
    data.sensor_fit = "HORIZONTAL"
    _set_optics(data, optics, dof_settings)
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler = pose
    return obj


def _set_optics(
    data: Any, optics: tuple[float, float, float], dof_settings: tuple[float | None, float | None]
) -> None:
    data.lens, data.sensor_width, data.sensor_height = optics
    f_number, focus = dof_settings
    dof: Any = data.dof
    dof.use_dof = focus is not None and f_number is not None
    if dof.use_dof:
        dof.aperture_fstop = f_number
        dof.focus_distance = focus


def _report(
    obj: Any, unit: float, corners: list[Point], target: Point | None, focus: float | None
) -> dict[str, Any]:
    data = obj.data
    dof: Any = data.dof
    optics = (data.lens, data.sensor_width, data.sensor_height)

    def project(point: Sequence[float]) -> tuple[float, float] | None:
        return _project(obj.matrix_world, point, *optics)

    bounds, in_frame = _frame_bounds([project(c) for c in corners])
    offset = project(target) if target is not None else None
    return {
        "name": obj.name,
        "parent_name": obj.parent.name if obj.parent else None,
        "location_mm": [value * unit for value in _world_pose(obj)[0]],
        "focal_length_mm": data.lens,
        "sensor_width_mm": data.sensor_width,
        "sensor_height_mm": data.sensor_height,
        "resolution_px": [int(value) for value in obj["resolution_px"]],
        "frame": _frame(obj),
        "fov_deg": [math.degrees(data.angle_x), math.degrees(data.angle_y)],
        "target_mm": _scaled(target, unit),
        "frame_offset_pct": list(offset) if offset is not None else None,
        "target_bounds_pct": bounds,
        "target_fully_in_frame": in_frame,
        "f_number": dof.aperture_fstop if focus is not None else None,
        "focus_distance_mm": dof.focus_distance * unit if focus is not None else None,
    }


def _scaled(point: Point | None, unit: float) -> list[float] | None:
    return None if point is None else [value * unit for value in point]


def _custom_properties(
    resolution: tuple[int, int],
    focus_info: tuple[float | None, float | None, float],
    labels: tuple[str | float | None, ...],
    aim: tuple[Point | None, tuple[float, float], str | None],
) -> dict[str, Any]:
    f_number, focus, unit = focus_info
    target, frame_offset_pct, target_name = aim
    properties: dict[str, Any] = {"resolution_px": list(resolution)}
    if focus is not None:
        properties |= {"f_number": f_number, "focus_distance_mm": focus * unit}
    properties |= {
        key: value
        for key, value in zip((*NAMES, "frame"), labels, strict=True)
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
