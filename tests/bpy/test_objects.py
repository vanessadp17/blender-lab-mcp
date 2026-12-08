import bpy
import pytest

from blender_lab.blender_side.objects import create_box, create_cylinder

TABLE_MM = (1200, 750, 740)


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def test_table_reads_back_its_real_size_in_millimetres() -> None:
    info = create_box("table", TABLE_MM, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx(TABLE_MM)
    obj = bpy.data.objects[info["name"]]
    assert tuple(obj.dimensions) == pytest.approx((1.2, 0.75, 0.74))
    assert tuple(obj.scale) == (1, 1, 1)


def test_box_stands_on_its_location_with_the_origin_at_the_base_centre() -> None:
    info = create_box("table", TABLE_MM, (0, 0, 100))
    obj = bpy.data.objects[info["name"]]
    corners = [obj.matrix_world @ v.co for v in obj.data.vertices]
    assert min(c.z for c in corners) == pytest.approx(0.1)
    assert max(c.z for c in corners) == pytest.approx(0.84)
    assert (min(c.x for c in corners) + max(c.x for c in corners)) / 2 == pytest.approx(0)


def test_location_round_trips_in_millimetres() -> None:
    info = create_box("table", TABLE_MM, (500, -250, 100))
    assert info["location_mm"] == pytest.approx((500, -250, 100))
    assert tuple(bpy.data.objects[info["name"]].location) == pytest.approx((0.5, -0.25, 0.1))


def test_millimetre_scene_units_still_read_back_millimetres() -> None:
    bpy.context.scene.unit_settings.scale_length = 0.001
    info = create_box("table", TABLE_MM, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx(TABLE_MM)
    assert bpy.data.objects[info["name"]].dimensions.x == pytest.approx(1200)


def test_a_repeated_name_returns_the_name_blender_assigned() -> None:
    first = create_box("table", TABLE_MM, (0, 0, 0))
    second = create_box("table", TABLE_MM, (0, 0, 0))
    assert first["name"] == "table"
    assert second["name"] == "table.001"


def test_cylinder_reads_back_diameter_and_height_in_millimetres() -> None:
    info = create_cylinder("pipe", 80, 300, (0, 0, 0))
    assert info["dimensions_mm"] == pytest.approx((80, 80, 300))
    obj = bpy.data.objects[info["name"]]
    assert tuple(obj.dimensions) == pytest.approx((0.08, 0.08, 0.3))
    assert tuple(obj.scale) == (1, 1, 1)


def test_cylinder_stands_on_its_location_with_the_origin_at_the_base_centre() -> None:
    info = create_cylinder("pipe", 80, 300, (100, -50, 20))
    obj = bpy.data.objects[info["name"]]
    corners = [obj.matrix_world @ v.co for v in obj.data.vertices]
    assert min(c.z for c in corners) == pytest.approx(0.02)
    assert max(c.z for c in corners) == pytest.approx(0.32)
    assert (min(c.x for c in corners) + max(c.x for c in corners)) / 2 == pytest.approx(0.1)
    assert info["location_mm"] == pytest.approx((100, -50, 20))


def test_a_child_is_parented_and_keeps_its_world_position() -> None:
    top = create_box("top", TABLE_MM, (1000, 0, 700))
    leg = create_box("leg", (50, 50, 700), (1200, 100, 0), parent_name=top["name"])
    child = bpy.data.objects[leg["name"]]
    assert child.parent is bpy.data.objects[top["name"]]
    assert leg["parent_name"] == top["name"]
    assert leg["location_mm"] == pytest.approx((1200, 100, 0))
    assert tuple(child.matrix_world.translation) == pytest.approx((1.2, 0.1, 0))
    assert leg["dimensions_mm"] == pytest.approx((50, 50, 700))


def test_a_cylinder_can_be_parented_too() -> None:
    top = create_box("top", TABLE_MM, (0, 0, 700))
    leg = create_cylinder("leg", 50, 700, (100, 0, 0), parent_name=top["name"])
    assert bpy.data.objects[leg["name"]].parent is bpy.data.objects[top["name"]]


def test_a_missing_parent_is_an_error_and_leaves_no_object_behind() -> None:
    with pytest.raises(ValueError, match="ghost"):
        create_box("leg", (50, 50, 700), (0, 0, 0), parent_name="ghost")
    assert "leg" not in bpy.data.objects


def test_an_unparented_object_reports_no_parent() -> None:
    assert create_box("top", TABLE_MM, (0, 0, 0))["parent_name"] is None


def test_a_label_is_stored_as_a_custom_property_and_reported() -> None:
    info = create_box("top", TABLE_MM, (0, 0, 0), label="table")
    assert info["label"] == "table"
    assert bpy.data.objects[info["name"]]["label"] == "table"


def test_parts_and_their_parent_carry_separate_labels() -> None:
    top = create_box("top", TABLE_MM, (0, 0, 0), label="table")
    leg = create_cylinder("leg", 50, 700, (0, 0, 0), parent_name=top["name"], label="table_leg")
    assert bpy.data.objects[leg["name"]]["label"] == "table_leg"
    assert bpy.data.objects[top["name"]]["label"] == "table"


def test_an_unlabelled_object_has_no_label_property() -> None:
    info = create_box("top", TABLE_MM, (0, 0, 0))
    assert info["label"] is None
    assert "label" not in bpy.data.objects[info["name"]]
