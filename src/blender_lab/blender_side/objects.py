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
