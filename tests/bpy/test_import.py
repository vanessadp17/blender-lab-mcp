from pathlib import Path
from typing import Any

import bpy
import pytest

from blender_lab.blender_side.objects import import_model
from tests.model_files import (
    BOX_MM,
    write_box_glb,
    write_box_gltf,
    write_box_obj,
    write_stool_obj,
)

UNIT_M = {"mm": 0.001, "cm": 0.01, "m": 1.0}
SCENE_SCALES = [1.0, 0.001]


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def world_bounds(names: list[str]) -> tuple[list[float], list[float]]:
    corners = []
    for name in names:
        obj: Any = bpy.data.objects[name]
        corners += [obj.matrix_world @ v.co for v in obj.data.vertices]
    low = [min(c[i] for c in corners) for i in range(3)]
    high = [max(c[i] for c in corners) for i in range(3)]
    return low, high


def part_names(info: dict[str, Any]) -> list[str]:
    return [part["name"] for part in info["parts"]]


@pytest.mark.parametrize("scene_scale", SCENE_SCALES)
@pytest.mark.parametrize("unit", ["mm", "cm", "m"])
def test_an_obj_reads_back_its_true_size_in_any_unit_and_scene(
    unit: str, scene_scale: float, tmp_path: Path
) -> None:
    bpy.context.scene.unit_settings.scale_length = scene_scale
    path = write_box_obj(tmp_path, unit)
    info = import_model("box", str(path), "obj", UNIT_M[unit], (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx(BOX_MM, abs=1e-3)
    assert info["parts"][0]["dimensions_mm"] == pytest.approx(BOX_MM, abs=1e-3)
    assert info["scale_factor"] == pytest.approx(UNIT_M[unit] / scene_scale)
    low, high = world_bounds(part_names(info))
    size_in_scene = [(h - lo) * 1000 * scene_scale for lo, h in zip(low, high, strict=True)]
    assert size_in_scene == pytest.approx(BOX_MM, abs=1e-3)


@pytest.mark.parametrize("scene_scale", SCENE_SCALES)
@pytest.mark.parametrize("writer", [write_box_gltf, write_box_glb])
def test_a_gltf_reads_back_its_true_size_in_any_scene(
    writer: Any, scene_scale: float, tmp_path: Path
) -> None:
    bpy.context.scene.unit_settings.scale_length = scene_scale
    info = import_model("box", str(writer(tmp_path)), "gltf", 1.0, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx(BOX_MM, abs=1e-3)
    assert bpy.context.scene.unit_settings.scale_length == pytest.approx(scene_scale)


def test_a_wrong_unit_reads_back_wrong_so_it_can_be_caught(tmp_path: Path) -> None:
    info = import_model("box", str(write_box_obj(tmp_path, "mm")), "obj", 1.0, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx([v * 1000 for v in BOX_MM], rel=1e-6)


def test_parts_have_scale_one_and_sit_under_a_new_empty(tmp_path: Path) -> None:
    info = import_model("box", str(write_box_gltf(tmp_path)), "gltf", 1.0, (0, 0, 0))
    parent: Any = bpy.data.objects[info["name"]]
    assert parent.type == "EMPTY"
    for name in part_names(info):
        part: Any = bpy.data.objects[name]
        assert part.parent == parent
        assert tuple(part.matrix_world.to_scale()) == pytest.approx((1, 1, 1))
        assert tuple(part.scale) == pytest.approx((1, 1, 1))
    assert "root" not in bpy.data.objects


def test_the_combined_base_centre_lands_on_the_location(tmp_path: Path) -> None:
    info = import_model("stool", str(write_stool_obj(tmp_path)), "obj", 0.001, (1000, -500, 20))
    low, high = world_bounds(part_names(info))
    assert [(lo + h) / 2 for lo, h in zip(low[:2], high[:2], strict=True)] == pytest.approx(
        [1.0, -0.5]
    )
    assert low[2] == pytest.approx(0.02)
    assert info["location_mm"] == pytest.approx((1000, -500, 20))
    assert tuple(bpy.data.objects[info["name"]].location) == pytest.approx((1.0, -0.5, 0.02))


def test_each_part_keeps_its_own_size_and_its_origin_at_its_base(tmp_path: Path) -> None:
    info = import_model("stool", str(write_stool_obj(tmp_path)), "obj", 0.001, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx((400, 400, 500), abs=1e-3)
    sizes = {part["name"]: part["dimensions_mm"] for part in info["parts"]}
    assert sizes["seat"] == pytest.approx((400, 400, 50), abs=1e-3)
    assert sizes["leg"] == pytest.approx((50, 50, 450), abs=1e-3)
    seat: Any = bpy.data.objects["seat"]
    assert tuple(seat.matrix_world.translation) == pytest.approx((0, 0, 0.45))


def test_a_label_lands_on_the_parent_and_every_part(tmp_path: Path) -> None:
    info = import_model(
        "stool", str(write_stool_obj(tmp_path)), "obj", 0.001, (0, 0, 0), label="stool"
    )
    for name in [info["name"], *part_names(info)]:
        assert bpy.data.objects[name]["label"] == "stool"


def test_parts_sharing_one_mesh_are_each_baked_once(tmp_path: Path) -> None:
    info = import_model("pair", str(write_box_gltf(tmp_path, twin=True)), "gltf", 1.0, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx((500, 200, 300), abs=1e-3)
    assert [part["dimensions_mm"] for part in info["parts"]] == [
        pytest.approx(BOX_MM, abs=1e-3),
        pytest.approx(BOX_MM, abs=1e-3),
    ]
    meshes = {bpy.data.objects[name].data for name in part_names(info)}
    assert len(meshes) == 2


def test_a_file_without_meshes_is_refused_and_leaves_nothing(tmp_path: Path) -> None:
    path = write_box_gltf(tmp_path, "nothing", with_mesh=False)
    with pytest.raises(ValueError, match="no meshes"):
        import_model("nothing", str(path), "gltf", 1.0, (0, 0, 0))
    assert list(bpy.data.objects) == []
    assert bpy.context.scene.unit_settings.scale_length == 1.0
