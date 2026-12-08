from typing import Any

import bpy


def create_box(
    name: str,
    size_mm: tuple[float, float, float],
    location_mm: tuple[float, float, float],
    **_options: object,
) -> dict[str, Any]:
    scene = bpy.context.scene
    unit = 1000 * scene.unit_settings.scale_length
    width, depth, height = (value / unit for value in size_mm)
    x, y = width / 2, depth / 2
    vertices = [(sx * x, sy * y, z) for z in (0, height) for sy in (-1, 1) for sx in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (1, 5, 7, 3), (3, 7, 6, 2), (2, 6, 4, 0)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.location = tuple(value / unit for value in location_mm)
    bpy.context.view_layer.update()
    return {
        "name": obj.name,
        "dimensions_mm": [value * unit for value in obj.dimensions],
        "location_mm": [value * unit for value in obj.location],
    }
