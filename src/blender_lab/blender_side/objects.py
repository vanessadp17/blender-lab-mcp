import math
from collections.abc import Sequence
from typing import Any

import bpy


def create_box(
    name: str,
    size_mm: tuple[float, float, float],
    location_mm: tuple[float, float, float],
    parent_name: str | None = None,
    label: str | None = None,
    **_options: object,
) -> dict[str, Any]:
    scene = bpy.context.scene
    unit = 1000 * scene.unit_settings.scale_length
    width, depth, height = (value / unit for value in size_mm)
    x, y = width / 2, depth / 2
    vertices = [(sx * x, sy * y, z) for z in (0, height) for sy in (-1, 1) for sx in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (1, 5, 7, 3), (3, 7, 6, 2), (2, 6, 4, 0)]
    return _link(name, vertices, faces, location_mm, unit, parent_name, label)


def create_cylinder(
    name: str,
    diameter_mm: float,
    height_mm: float,
    location_mm: tuple[float, float, float],
    parent_name: str | None = None,
    label: str | None = None,
    **_options: object,
) -> dict[str, Any]:
    unit = 1000 * bpy.context.scene.unit_settings.scale_length
    radius, height = diameter_mm / unit / 2, height_mm / unit
    # a multiple of four keeps vertices on both axes so the extents equal the diameter
    count = 64
    ring = [
        (radius * math.cos(2 * math.pi * i / count), radius * math.sin(2 * math.pi * i / count))
        for i in range(count)
    ]
    vertices = [(x, y, z) for z in (0, height) for x, y in ring]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces += [(i, (i + 1) % count, count + (i + 1) % count, count + i) for i in range(count)]
    return _link(name, vertices, faces, location_mm, unit, parent_name, label)


def create_sphere(
    name: str,
    diameter_mm: float,
    location_mm: tuple[float, float, float],
    parent_name: str | None = None,
    label: str | None = None,
    **_options: object,
) -> dict[str, Any]:
    unit = _unit()
    radius = diameter_mm / unit / 2
    # 64 segments and an even ring count put vertices on every axis, so the extents are exact
    segments, rings = 64, 32
    vertices = [(0.0, 0.0, 0.0)]
    for ring in range(1, rings):
        polar = math.pi * ring / rings
        z, across = radius - radius * math.cos(polar), radius * math.sin(polar)
        vertices += [
            (
                across * math.cos(2 * math.pi * i / segments),
                across * math.sin(2 * math.pi * i / segments),
                z,
            )
            for i in range(segments)
        ]
    vertices.append((0.0, 0.0, 2 * radius))
    top = len(vertices) - 1

    def at(ring: int, i: int) -> int:
        return 1 + (ring - 1) * segments + i % segments

    faces: list[tuple[int, ...]] = [(0, at(1, i + 1), at(1, i)) for i in range(segments)]
    faces += [
        (at(ring, i), at(ring, i + 1), at(ring + 1, i + 1), at(ring + 1, i))
        for ring in range(1, rings - 1)
        for i in range(segments)
    ]
    faces += [(at(rings - 1, i), at(rings - 1, i + 1), top) for i in range(segments)]
    return _link(name, vertices, faces, location_mm, unit, parent_name, label)


def create_plane(
    name: str,
    size_mm: tuple[float, float],
    location_mm: tuple[float, float, float],
    parent_name: str | None = None,
    label: str | None = None,
    **_options: object,
) -> dict[str, Any]:
    unit = _unit()
    x, y = (value / unit / 2 for value in size_mm)
    vertices = [(-x, -y, 0.0), (x, -y, 0.0), (x, y, 0.0), (-x, y, 0.0)]
    return _link(name, vertices, [(0, 1, 2, 3)], location_mm, unit, parent_name, label)


def import_model(
    name: str,
    path: str,
    file_format: str,
    unit_m: float,
    location_mm: tuple[float, float, float],
    label: str | None = None,
    **_options: object,
) -> dict[str, Any]:
    scene, unit = bpy.context.scene, _unit()
    before = set(bpy.data.objects)
    try:
        _run_importer(scene, path, file_format)
        added = [obj for obj in bpy.data.objects if obj not in before]
        factor = unit_m / scene.unit_settings.scale_length
        parts = _bake_parts(added, factor)
        parent = _gather(name, parts, tuple(value / unit for value in location_mm))
    except Exception:
        _remove([obj for obj in bpy.data.objects if obj not in before])
        raise
    if label is not None:
        for obj in [parent, *parts]:
            obj["label"] = label
    low, high = _bounds(parts)
    return {
        "name": parent.name,
        "label": label,
        "dimensions_mm": [(h - lo) * unit for lo, h in zip(low, high, strict=True)],
        "location_mm": [value * unit for value in parent.location],
        "scale_factor": factor,
        "parts": [
            {"name": part.name, "dimensions_mm": [value * unit for value in part.dimensions]}
            for part in sorted(parts, key=lambda part: part.name)
        ],
    }


def _run_importer(scene: Any, path: str, file_format: str) -> None:
    # the glTF importer divides by the unit scale and the OBJ one does not, so neither sees it
    saved = scene.unit_settings.scale_length
    scene.unit_settings.scale_length = 1.0
    try:
        if file_format == "obj":
            bpy.ops.wm.obj_import(filepath=path)
        else:
            bpy.ops.import_scene.gltf(filepath=path)
    finally:
        scene.unit_settings.scale_length = saved


def _bake_parts(added: list[Any], factor: float) -> list[Any]:
    bpy.context.view_layer.update()
    parts = [obj for obj in added if obj.type == "MESH"]
    if not parts:
        raise ValueError("the file holds no meshes")
    worlds = [(part, part.matrix_world.copy()) for part in parts]
    for part, world in worlds:
        for row in range(3):
            for col in range(4):
                world[row][col] *= factor
        if part.data.users > 1:
            part.data = part.data.copy()
        part.parent = None
        part.rotation_mode = "XYZ"
        part.location, part.rotation_euler, part.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
        part.data.transform(world)
        _origin_to_base(part, world)
    _remove([obj for obj in added if obj.type != "MESH"])
    return parts


def _origin_to_base(part: Any, scratch: Any) -> None:
    coords = [v.co for v in part.data.vertices]
    low = [min(c[i] for c in coords) for i in range(3)]
    high = [max(c[i] for c in coords) for i in range(3)]
    base = ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2])
    scratch.identity()
    scratch.translation = tuple(-value for value in base)
    part.data.transform(scratch)
    part.location = base


def _bounds(parts: list[Any]) -> tuple[list[float], list[float]]:
    bpy.context.view_layer.update()
    corners = [
        [sum(m[i][j] * c[j] for j in range(3)) + m[i][3] for i in range(3)]
        for part in parts
        for m in (part.matrix_world,)
        for c in part.bound_box
    ]
    return [min(c[i] for c in corners) for i in range(3)], [
        max(c[i] for c in corners) for i in range(3)
    ]


def _gather(name: str, parts: list[Any], target: tuple[float, ...]) -> Any:
    low, high = _bounds(parts)
    base = ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2])
    for part in parts:
        part.location = tuple(
            p + t - b for p, t, b in zip(part.location, target, base, strict=True)
        )
    parent = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(parent)
    parent.location = target
    bpy.context.view_layer.update()
    for part in parts:
        part.parent = parent
        part.matrix_parent_inverse = parent.matrix_world.inverted()
    bpy.context.view_layer.update()
    return parent


def _link(
    name: str,
    vertices: Sequence[tuple[float, float, float]],
    faces: Sequence[tuple[int, ...]],
    location_mm: tuple[float, float, float],
    unit: float,
    parent_name: str | None,
    label: str | None,
) -> dict[str, Any]:
    parent = None
    if parent_name is not None:
        parent = bpy.data.objects.get(parent_name)
        if parent is None:
            raise ValueError(f"parent object {parent_name!r} does not exist")
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = tuple(value / unit for value in location_mm)
    if label is not None:
        obj["label"] = label
    if parent is not None:
        bpy.context.view_layer.update()
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    bpy.context.view_layer.update()
    return {
        "name": obj.name,
        "parent_name": parent.name if parent else None,
        "label": label,
        "dimensions_mm": [value * unit for value in obj.dimensions],
        "location_mm": [value * unit for value in obj.location],
    }


def move_object(
    name: str, location_mm: tuple[float, float, float], **_options: object
) -> dict[str, Any]:
    obj, unit = _existing(name), _unit()
    matrix = obj.matrix_world.copy()
    matrix.translation = tuple(value / unit for value in location_mm)
    obj.matrix_world = matrix
    bpy.context.view_layer.update()
    return _readback(obj, unit, None)


def rotate_object(
    name: str, rotation_deg: tuple[float, float, float], **_options: object
) -> dict[str, Any]:
    obj, unit = _existing(name), _unit()
    location, rotation, scale = obj.matrix_world.decompose()
    euler = rotation.to_euler("XYZ")
    euler.x, euler.y, euler.z = (math.radians(angle) for angle in rotation_deg)
    turn = euler.to_matrix()
    matrix = obj.matrix_world.copy()
    for row in range(3):
        for col in range(3):
            matrix[row][col] = turn[row][col] * scale[col]
    matrix.translation = location
    obj.matrix_world = matrix
    bpy.context.view_layer.update()
    return _readback(obj, unit, euler)


def delete_object(name: str, with_children: bool = False, **_options: object) -> dict[str, Any]:
    obj = _existing(name)
    doomed = [obj, *obj.children_recursive] if with_children else [obj]
    kept = [] if with_children else list(obj.children)
    for child in kept:
        world = child.matrix_world.copy()
        child.parent = None
        child.matrix_world = world
    names = sorted(item.name for item in doomed)
    _remove(doomed)
    bpy.context.view_layer.update()
    left = [n for n in names if n in bpy.data.objects]
    if left:
        raise ValueError(f"objects {left} are still in the scene after deleting")
    return {"deleted": names, "kept": sorted(child.name for child in kept)}


def clear_scene(**_options: object) -> dict[str, Any]:
    scene = bpy.context.scene
    objects = list(scene.objects)
    names = sorted(obj.name for obj in objects)
    _remove(objects)
    bpy.context.view_layer.update()
    return {"removed": names, "remaining": len(scene.objects)}


def _remove(objects: list[Any]) -> None:
    data_blocks = {"MESH": bpy.data.meshes, "CAMERA": bpy.data.cameras, "LIGHT": bpy.data.lights}
    for obj in objects:
        data, blocks = obj.data, data_blocks.get(obj.type)
        bpy.data.objects.remove(obj, do_unlink=True)
        if blocks is not None and data is not None and data.users == 0:
            blocks.remove(data)


def _unit() -> float:
    return 1000 * bpy.context.scene.unit_settings.scale_length


def _existing(name: str) -> Any:
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise ValueError(f"object {name!r} does not exist")
    return obj


def _readback(obj: Any, unit: float, near: Any) -> dict[str, Any]:
    location, rotation, _scale = obj.matrix_world.decompose()
    # reading back near the requested angles keeps an equivalent triple from flipping
    euler = rotation.to_euler("XYZ", near) if near is not None else rotation.to_euler("XYZ")
    return {
        "name": obj.name,
        "parent_name": obj.parent.name if obj.parent else None,
        "label": obj.get("label"),
        "dimensions_mm": [value * unit for value in obj.dimensions],
        "location_mm": [value * unit for value in location],
        "rotation_deg": [math.degrees(angle) for angle in euler],
    }
