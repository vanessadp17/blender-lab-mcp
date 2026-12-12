from pathlib import Path
from typing import Any

import bpy
import pytest

from blender_lab.blender_side.objects import create_box
from blender_lab.blender_side.project import (
    current_project,
    new_project,
    open_project,
    save_project,
)

VERSION = {"blender_version": bpy.app.version_string}


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def test_a_scene_that_was_never_saved_has_no_name_or_path() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    assert current_project() == {**VERSION, "name": None, "path": None, "object_count": 1}


def test_a_new_project_is_an_empty_saved_scene_in_metres(tmp_path: Path) -> None:
    create_box("old", (10, 10, 10), (0, 0, 0))
    path = tmp_path / "deep" / "shop" / "shop.blend"
    assert new_project(str(path)) == {**VERSION, "name": "shop", "path": str(path)}
    assert path.is_file()
    assert current_project() == {**VERSION, "name": "shop", "path": str(path), "object_count": 0}
    units = bpy.context.scene.unit_settings
    assert (units.system, units.scale_length) == ("METRIC", 1.0)


def test_saving_in_place_keeps_the_path_and_the_objects(tmp_path: Path) -> None:
    path = tmp_path / "shop.blend"
    new_project(str(path))
    create_box("table", (1200, 750, 740), (0, 0, 0))
    assert save_project() == {**VERSION, "name": "shop", "path": str(path)}
    bpy.ops.wm.open_mainfile(filepath=str(path))
    size: Any = bpy.data.objects["table"].dimensions
    assert list(size) == pytest.approx([1.2, 0.75, 0.74])


def test_saving_under_a_path_names_an_unsaved_scene(tmp_path: Path) -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    path = tmp_path / "desk" / "desk.blend"
    assert save_project(str(path)) == {**VERSION, "name": "desk", "path": str(path)}
    assert current_project()["object_count"] == 1


def test_opening_brings_back_the_saved_objects(tmp_path: Path) -> None:
    path = tmp_path / "shop.blend"
    new_project(str(path))
    create_box("table", (1200, 750, 740), (0, 0, 0))
    save_project()
    new_project(str(tmp_path / "other.blend"))
    assert open_project(str(path)) == {**VERSION, "name": "shop", "path": str(path)}
    size: Any = bpy.data.objects["table"].dimensions
    assert list(size) == pytest.approx([1.2, 0.75, 0.74])


def test_scripts_inside_an_opened_file_do_not_run(tmp_path: Path) -> None:
    path = tmp_path / "shop.blend"
    new_project(str(path))
    text = bpy.data.texts.new("startup.py")
    text.write("import bpy\nbpy.app.driver_namespace['ran'] = True")
    text.use_module = True
    save_project()
    open_project(str(path))
    assert "ran" not in bpy.app.driver_namespace
