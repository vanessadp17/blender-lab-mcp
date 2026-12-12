from typing import Any

import bpy

Colour = tuple[float, float, float]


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
