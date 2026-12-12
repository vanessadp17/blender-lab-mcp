from typing import Any

import bpy
import pytest

from blender_lab.blender_side.look import set_material
from blender_lab.blender_side.objects import create_box

RED = (0.8, 0.05, 0.02)


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def principled(material: Any) -> Any:
    assert material.node_tree is not None
    return next(n for n in material.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")


def test_base_colour_lands_on_the_principled_node_and_the_viewport() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    info = set_material("table", RED)
    material: Any = bpy.data.objects["table"].active_material
    assert material is not None
    assert info == {
        "name": "table",
        "material": material.name,
        "base_color_linear": pytest.approx(RED),
    }
    assert tuple(principled(material).inputs["Base Color"].default_value) == pytest.approx(
        (*RED, 1)
    )
    assert tuple(material.diffuse_color) == pytest.approx((*RED, 1))


def test_one_material_replaces_every_slot() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    mesh: Any = bpy.data.objects["table"].data
    mesh.materials.append(bpy.data.materials.new("old one"))
    mesh.materials.append(bpy.data.materials.new("old two"))
    set_material("table", RED)
    assert [m.name for m in mesh.materials if m is not None] == ["table"]


def test_a_second_call_updates_the_same_material() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    first = set_material("table", RED)
    second = set_material("table", (0.1, 0.2, 0.3))
    assert second["material"] == first["material"]
    assert second["base_color_linear"] == pytest.approx((0.1, 0.2, 0.3))
    assert len(bpy.data.materials) == 1


def test_a_material_without_a_principled_node_gets_one() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    set_material("table", RED)
    material = bpy.data.materials["table"]
    assert material.node_tree is not None
    material.node_tree.nodes.remove(principled(material))
    info = set_material("table", (0.1, 0.2, 0.3))
    assert info["base_color_linear"] == pytest.approx((0.1, 0.2, 0.3))
    assert material.node_tree.nodes["Material Output"].inputs["Surface"].is_linked


def test_a_missing_object_is_refused() -> None:
    with pytest.raises(ValueError, match="does not exist"):
        set_material("ghost", RED)


def test_an_object_that_is_not_a_mesh_is_refused() -> None:
    camera = bpy.data.objects.new("phone", bpy.data.cameras.new("phone"))
    bpy.context.scene.collection.objects.link(camera)
    with pytest.raises(ValueError, match="not a mesh"):
        set_material("phone", RED)
