import math
from typing import Any

import bpy

Colour = tuple[float, float, float]
Point = tuple[float, float, float]


def set_material(
    name: str,
    base_color_linear: Colour | None = None,
    texture_path: str | None = None,
    texture_size_mm: float | None = None,
    **_options: object,
) -> dict[str, Any]:
    if (base_color_linear is None) == (texture_path is None):
        raise ValueError("give one of base_color_linear and texture_path")
    obj = _existing(name)
    if obj.type != "MESH":
        raise ValueError(f"object {name!r} is a {obj.type.lower()}, not a mesh")
    material: Any = bpy.data.materials.get(obj.name) or bpy.data.materials.new(obj.name)
    base = _principled(material).inputs["Base Color"]
    for link in list(base.links):
        material.node_tree.links.remove(link)
    if base_color_linear is not None:
        base.default_value = (*base_color_linear, 1.0)
        material.diffuse_color = (*base_color_linear, 1.0)
        texture = None
    else:
        texture = _texture(obj, material, str(texture_path), texture_size_mm)
        material.diffuse_color = (1.0, 1.0, 1.0, 1.0)
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return {
        "name": obj.name,
        "material": material.name,
        "base_color_linear": list(base.default_value)[:3] if texture is None else None,
        "texture": None,
        "texture_size_px": None,
        "texture_size_mm": None,
        **(texture or {}),
    }


def _texture(obj: Any, material: Any, path: str, size_mm: float | None) -> dict[str, Any]:
    if size_mm is None and not obj.data.uv_layers:
        raise ValueError(
            f"object {obj.name!r} has no UV map: give texture_size_mm to repeat the texture"
        )
    image: Any = bpy.data.images.load(path, check_existing=True)
    if tuple(image.size) == (0, 0):
        raise ValueError(f"blender could not read the image {path!r}")
    tree = material.node_tree
    image_node = _node(tree, "ShaderNodeTexImage", "syren texture")
    image_node.image = image
    tree.links.new(image_node.outputs["Color"], _principled(material).inputs["Base Color"])
    coordinates = _node(tree, "ShaderNodeTexCoord", "syren coordinates")
    if size_mm is None:
        image_node.projection = "FLAT"
        tree.links.new(coordinates.outputs["UV"], image_node.inputs["Vector"])
        repeat = None
    else:
        unit = 1000 * bpy.context.scene.unit_settings.scale_length
        mapping = _node(tree, "ShaderNodeMapping", "syren mapping")
        mapping.inputs["Scale"].default_value = (unit / size_mm,) * 3
        image_node.projection = "BOX"
        tree.links.new(coordinates.outputs["Object"], mapping.inputs["Vector"])
        tree.links.new(mapping.outputs["Vector"], image_node.inputs["Vector"])
        repeat = unit / mapping.inputs["Scale"].default_value[0]
    return {
        "texture": bpy.path.abspath(image.filepath),
        "texture_size_px": list(image.size),
        "texture_size_mm": repeat,
    }


def _node(tree: Any, kind: str, name: str) -> Any:
    found = tree.nodes.get(name)
    if found is None:
        found = tree.nodes.new(kind)
        found.name = name
    return found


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
