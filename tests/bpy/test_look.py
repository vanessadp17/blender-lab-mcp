import math
from pathlib import Path
from typing import Any

import bpy
import pytest
from PIL import Image

from blender_lab.blender_side.look import add_light, set_material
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
        "texture": None,
        "texture_size_px": None,
        "texture_size_mm": None,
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


WHITE = (1.0, 1.0, 1.0)
DOWN = (0.0, 0.0, -1.0)


def test_a_point_light_takes_its_power_in_watts() -> None:
    info = add_light("bulb", "point", (500, -250, 2400), 60, WHITE)
    light: Any = bpy.data.objects[info["name"]]
    assert light.data.type == "POINT"
    assert light.data.energy == pytest.approx(60)
    assert tuple(light.location) == pytest.approx((0.5, -0.25, 2.4))
    assert info["kind"] == "point"
    assert info["energy"] == pytest.approx(60)
    assert info["location_mm"] == pytest.approx((500, -250, 2400))
    assert info["size_mm"] is None
    assert info["target_mm"] is None


def test_an_area_light_is_a_square_of_its_size_and_points_down() -> None:
    info = add_light("panel", "area", (0, 0, 2500), 200, (1.0, 0.5, 0.25), size_mm=600)
    light: Any = bpy.data.objects[info["name"]].data
    assert (light.type, light.shape) == ("AREA", "SQUARE")
    assert light.size == pytest.approx(0.6)
    assert tuple(light.color) == pytest.approx((1.0, 0.5, 0.25))
    assert info["size_mm"] == pytest.approx(600)
    assert info["color_linear"] == pytest.approx((1.0, 0.5, 0.25))
    assert info["direction"] == pytest.approx(DOWN, abs=1e-6)


def test_a_sun_takes_its_irradiance_as_energy() -> None:
    info = add_light("sun", "sun", (0, 0, 10000), 1000, WHITE)
    assert bpy.data.objects[info["name"]].data.type == "SUN"
    assert info["energy"] == pytest.approx(1000)
    assert info["direction"] == pytest.approx(DOWN, abs=1e-6)


@pytest.mark.parametrize(
    ("location", "look_at"),
    [
        ((0, 0, 1000), (1000, 0, 0)),
        ((0, 0, 1000), (0, -1000, 0)),
        ((300, 400, 0), (0, 0, 0)),
        ((0, 0, 0), (0, 0, 500)),
    ],
)
def test_a_light_aimed_at_a_point_faces_it(
    location: tuple[float, float, float], look_at: tuple[float, float, float]
) -> None:
    info = add_light("key", "area", location, 100, WHITE, size_mm=500, look_at_mm=look_at)
    offset = [b - a for a, b in zip(location, look_at, strict=True)]
    length = math.hypot(*offset)
    assert info["direction"] == pytest.approx([v / length for v in offset], abs=1e-6)
    assert info["target_mm"] == pytest.approx(look_at)


def test_a_light_aimed_at_an_object_faces_its_bounding_box_centre() -> None:
    create_box("crate", (600, 600, 600), (2000, 0, 0))
    info = add_light("sun", "sun", (0, 0, 2300), 3, WHITE, target_name="crate")
    assert info["target_mm"] == pytest.approx((2000, 0, 300))
    assert info["direction"] == pytest.approx((1 / math.sqrt(2), 0, -1 / math.sqrt(2)), abs=1e-6)


def test_millimetre_scene_units_still_place_the_light_in_millimetres() -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    info = add_light("panel", "area", (0, 0, 2500), 200, WHITE, size_mm=600)
    light: Any = bpy.data.objects[info["name"]]
    assert light.location.z == pytest.approx(2500)
    assert light.data.size == pytest.approx(600)
    assert info["location_mm"] == pytest.approx((0, 0, 2500))
    assert info["size_mm"] == pytest.approx(600)


@pytest.mark.parametrize(
    ("kind", "aim", "message"),
    [
        ("point", {"look_at_mm": (0, 0, 0)}, "point light shines every way"),
        ("area", {"target_name": "ghost"}, "does not exist"),
        ("area", {"look_at_mm": (0, 0, 1000)}, "at its own location"),
        ("sun", {"look_at_mm": (0, 0, 0), "target_name": "x"}, "not both"),
    ],
)
def test_a_light_that_cannot_be_aimed_is_refused(
    kind: str, aim: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        add_light("key", kind, (0, 0, 1000), 100, WHITE, **aim)
    assert "key" not in bpy.data.objects


def checker(folder: Path, name: str = "checker.png", size: tuple[int, int] = (8, 4)) -> Path:
    path = folder / name
    image = Image.new("RGB", size, (255, 255, 255))
    for x in range(0, size[0], 2):
        image.putpixel((x, 0), (0, 0, 0))
    image.save(path)
    return path


def base_color_source(material: Any) -> Any:
    links = principled(material).inputs["Base Color"].links
    return links[0].from_node if links else None


def test_a_texture_repeats_at_its_real_size_without_uvs(tmp_path: Path) -> None:
    create_box("crate", (600, 600, 600), (0, 0, 0))
    path = checker(tmp_path)
    info = set_material("crate", texture_path=str(path), texture_size_mm=500)
    material: Any = bpy.data.objects["crate"].active_material
    image_node = base_color_source(material)
    assert image_node.bl_idname == "ShaderNodeTexImage"
    assert image_node.projection == "BOX"
    mapping = image_node.inputs["Vector"].links[0].from_node
    assert mapping.bl_idname == "ShaderNodeMapping"
    assert tuple(mapping.inputs["Scale"].default_value) == pytest.approx((2, 2, 2))
    source = mapping.inputs["Vector"].links[0]
    assert (source.from_node.bl_idname, source.from_socket.name) == ("ShaderNodeTexCoord", "Object")
    assert info["texture"] == str(path)
    assert info["texture_size_px"] == [8, 4]
    assert info["texture_size_mm"] == pytest.approx(500)
    assert info["base_color_linear"] is None


def test_a_texture_size_holds_in_a_millimetre_scene(tmp_path: Path) -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    create_box("crate", (600, 600, 600), (0, 0, 0))
    info = set_material("crate", texture_path=str(checker(tmp_path)), texture_size_mm=500)
    material: Any = bpy.data.objects["crate"].active_material
    mapping = base_color_source(material).inputs["Vector"].links[0].from_node
    assert tuple(mapping.inputs["Scale"].default_value) == pytest.approx((0.002,) * 3)
    assert info["texture_size_mm"] == pytest.approx(500)


def test_a_texture_without_a_size_follows_the_uv_map(tmp_path: Path) -> None:
    create_box("crate", (600, 600, 600), (0, 0, 0))
    mesh: Any = bpy.data.objects["crate"].data
    mesh.uv_layers.new(name="UVMap")
    info = set_material("crate", texture_path=str(checker(tmp_path)))
    material: Any = bpy.data.objects["crate"].active_material
    image_node = base_color_source(material)
    assert image_node.projection == "FLAT"
    source = image_node.inputs["Vector"].links[0]
    assert (source.from_node.bl_idname, source.from_socket.name) == ("ShaderNodeTexCoord", "UV")
    assert info["texture_size_mm"] is None


def test_a_texture_without_a_size_needs_a_uv_map(tmp_path: Path) -> None:
    create_box("crate", (600, 600, 600), (0, 0, 0))
    with pytest.raises(ValueError, match="no UV map"):
        set_material("crate", texture_path=str(checker(tmp_path)))


def test_a_second_texture_reuses_the_nodes_and_the_image(tmp_path: Path) -> None:
    create_box("crate", (600, 600, 600), (0, 0, 0))
    path = checker(tmp_path)
    set_material("crate", texture_path=str(path), texture_size_mm=500)
    info = set_material("crate", texture_path=str(path), texture_size_mm=250)
    material: Any = bpy.data.objects["crate"].active_material
    kinds = [node.bl_idname for node in material.node_tree.nodes]
    assert kinds.count("ShaderNodeTexImage") == 1
    assert kinds.count("ShaderNodeMapping") == 1
    assert len(bpy.data.images) == 1
    assert info["texture_size_mm"] == pytest.approx(250)


def test_a_colour_after_a_texture_replaces_it(tmp_path: Path) -> None:
    create_box("crate", (600, 600, 600), (0, 0, 0))
    set_material("crate", texture_path=str(checker(tmp_path)), texture_size_mm=500)
    info = set_material("crate", RED)
    material: Any = bpy.data.objects["crate"].active_material
    assert base_color_source(material) is None
    assert info["base_color_linear"] == pytest.approx(RED)
    assert info["texture"] is None


def test_an_unreadable_image_is_refused(tmp_path: Path) -> None:
    create_box("crate", (600, 600, 600), (0, 0, 0))
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image")
    with pytest.raises(ValueError, match="could not read"):
        set_material("crate", texture_path=str(broken), texture_size_mm=500)


@pytest.mark.parametrize("arguments", [{}, {"base_color_linear": RED, "texture_path": "x.png"}])
def test_a_material_takes_exactly_one_of_colour_and_texture(arguments: dict[str, Any]) -> None:
    create_box("crate", (600, 600, 600), (0, 0, 0))
    with pytest.raises(ValueError, match="one of"):
        set_material("crate", **arguments)
