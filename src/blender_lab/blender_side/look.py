import math
from typing import Any

import bpy

Colour = tuple[float, float, float]
Point = tuple[float, float, float]


def set_material(name: str, base_color_linear: Colour, **_options: object) -> dict[str, Any]:
    obj = _existing(name)
    if obj.type != "MESH":
        raise ValueError(f"object {name!r} is a {obj.type.lower()}, not a mesh")
    material: Any = bpy.data.materials.get(obj.name) or bpy.data.materials.new(obj.name)
    colour = (*base_color_linear, 1.0)
    _principled(material).inputs["Base Color"].default_value = colour
    material.diffuse_color = colour
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return {
        "name": obj.name,
        "material": material.name,
        "base_color_linear": list(_principled(material).inputs["Base Color"].default_value)[:3],
    }


def add_light(
    name: str,
    kind: str,
    location_mm: Point,
    energy: float,
    color_linear: Colour,
    size_mm: float | None = None,
    target_name: str | None = None,
    look_at_mm: Point | None = None,
    **_options: object,
) -> dict[str, Any]:
    unit = 1000 * bpy.context.scene.unit_settings.scale_length
    location = tuple(value / unit for value in location_mm)
    target = _light_target(kind, target_name, look_at_mm, unit)
    rotation = (0.0, 0.0, 0.0) if target is None else _facing(location, target)
    light_type: Any = kind.upper()
    data: Any = bpy.data.lights.new(name, type=light_type)
    data.energy = energy
    data.color = color_linear
    if size_mm is not None:
        data.shape = "SQUARE"
        data.size = size_mm / unit
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler = location, rotation
    bpy.context.view_layer.update()
    matrix = obj.matrix_world
    return {
        "name": obj.name,
        "kind": data.type.lower(),
        "energy": data.energy,
        "color_linear": list(data.color),
        "location_mm": [matrix[i][3] * unit for i in range(3)],
        "size_mm": data.size * unit if data.type == "AREA" else None,
        "direction": [-matrix[i][2] for i in range(3)],
        "target_mm": None if target is None else [value * unit for value in target],
    }


def _light_target(
    kind: str, target_name: str | None, look_at_mm: Point | None, unit: float
) -> Point | None:
    if target_name is not None and look_at_mm is not None:
        raise ValueError("aim at one of target_name and look_at_mm, not both")
    if kind == "point" and (target_name is not None or look_at_mm is not None):
        raise ValueError("a point light shines every way and cannot be aimed")
    if look_at_mm is not None:
        return (look_at_mm[0] / unit, look_at_mm[1] / unit, look_at_mm[2] / unit)
    if target_name is None:
        return None
    obj = _existing(target_name)
    matrix = obj.matrix_world
    corners = [
        [sum(matrix[i][j] * corner[j] for j in range(3)) + matrix[i][3] for i in range(3)]
        for corner in obj.bound_box
    ]
    low, high = ([f(c[i] for c in corners) for i in range(3)] for f in (min, max))
    return ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, (low[2] + high[2]) / 2)


def _facing(location: tuple[float, ...], target: Point) -> Point:
    dx, dy, dz = (t - s for s, t in zip(location, target, strict=True))
    length = math.hypot(dx, dy, dz)
    if length == 0:
        raise ValueError("a light cannot aim at its own location")
    # a light shines down -Z, so turning about X tilts it and turning about Z swings it round
    return (math.acos(-dz / length), 0.0, math.atan2(-dx, dy))


def _principled(material: Any) -> Any:
    nodes = material.node_tree.nodes
    found = next((n for n in nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if found is None:
        found = nodes.new("ShaderNodeBsdfPrincipled")
        output = next(n for n in nodes if n.bl_idname == "ShaderNodeOutputMaterial")
        material.node_tree.links.new(found.outputs["BSDF"], output.inputs["Surface"])
    return found


def _existing(name: str) -> Any:
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise ValueError(f"object {name!r} does not exist")
    return obj
