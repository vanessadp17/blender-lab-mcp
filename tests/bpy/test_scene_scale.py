import pytest

import bpy


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def add_cube(size: float) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=size)
    cube = bpy.context.active_object
    assert cube is not None
    return cube


def dimensions(obj: bpy.types.Object) -> tuple[float, float, float]:
    return (obj.dimensions.x, obj.dimensions.y, obj.dimensions.z)


def test_cube_of_size_two_reports_two_metres_per_side() -> None:
    assert dimensions(add_cube(2)) == pytest.approx((2, 2, 2))


def test_scaled_cube_reports_its_real_dimensions() -> None:
    cube = add_cube(1)
    cube.scale = (1.2, 0.75, 0.74)
    bpy.context.view_layer.update()
    assert dimensions(cube) == pytest.approx((1.2, 0.75, 0.74))


def test_render_writes_an_image(tmp_path) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 1
    scene.render.resolution_x = 32
    scene.render.resolution_y = 32
    scene.render.resolution_percentage = 100
    camera = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    target = tmp_path / "frame.png"
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)
    assert target.stat().st_size > 0
