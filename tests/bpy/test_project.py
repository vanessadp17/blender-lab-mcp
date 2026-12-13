from pathlib import Path
from typing import Any

import bpy
import pytest

from syren.blender_side.objects import create_box
from syren.blender_side.project import (
    current_project,
    mark_scene,
    new_project,
    open_project,
    save_project,
)
from syren.projects import record_save

UNMARKED = {"blender_version": bpy.app.version_string, "origin": None}
CREATED = {**UNMARKED, "origin": "created"}


@pytest.fixture(autouse=True)
def empty_scene() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def test_a_scene_that_was_never_saved_has_no_name_or_path() -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    assert current_project() == {**UNMARKED, "name": None, "path": None, "object_count": 1}


def test_a_new_project_is_an_empty_saved_scene_in_metres(tmp_path: Path) -> None:
    create_box("old", (10, 10, 10), (0, 0, 0))
    path = tmp_path / "deep" / "shop" / "shop.blend"
    assert new_project(str(path), "1.0.0") == {**CREATED, "name": "shop", "path": str(path)}
    assert path.is_file()
    assert current_project() == {**CREATED, "name": "shop", "path": str(path), "object_count": 0}
    units = bpy.context.scene.unit_settings
    assert (units.system, units.scale_length) == ("METRIC", 1.0)


def test_saving_in_place_keeps_the_path_and_the_objects(tmp_path: Path) -> None:
    path = tmp_path / "shop.blend"
    new_project(str(path), "1.0.0")
    create_box("table", (1200, 750, 740), (0, 0, 0))
    assert save_project() == {**CREATED, "name": "shop", "path": str(path)}
    bpy.ops.wm.open_mainfile(filepath=str(path))
    size: Any = bpy.data.objects["table"].dimensions
    assert list(size) == pytest.approx([1.2, 0.75, 0.74])


def test_saving_under_a_path_names_an_unsaved_scene(tmp_path: Path) -> None:
    create_box("table", (1200, 750, 740), (0, 0, 0))
    path = tmp_path / "desk" / "desk.blend"
    assert save_project(str(path), "1.0.0") == {**CREATED, "name": "desk", "path": str(path)}
    assert current_project()["object_count"] == 1


def test_opening_brings_back_the_saved_objects(tmp_path: Path) -> None:
    path = tmp_path / "shop.blend"
    new_project(str(path), "1.0.0")
    create_box("table", (1200, 750, 740), (0, 0, 0))
    save_project()
    new_project(str(tmp_path / "other.blend"), "1.0.0")
    assert open_project(str(path)) == {**CREATED, "name": "shop", "path": str(path)}
    size: Any = bpy.data.objects["table"].dimensions
    assert list(size) == pytest.approx([1.2, 0.75, 0.74])


def test_scripts_inside_an_opened_file_do_not_run(tmp_path: Path) -> None:
    path = tmp_path / "shop.blend"
    new_project(str(path), "1.0.0")
    text = bpy.data.texts.new("startup.py")
    text.write("import bpy\nbpy.app.driver_namespace['ran'] = True")
    text.use_module = True
    save_project()
    open_project(str(path))
    assert "ran" not in bpy.app.driver_namespace


def save_like_blender(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    return path


def mark() -> dict[str, Any]:
    held: Any = bpy.context.scene["syren_info"]
    return held.to_dict()


def test_a_scene_marked_before_its_first_save_is_created(tmp_path: Path) -> None:
    mark_scene("1.0.0")
    save_like_blender(tmp_path / "office.blend")
    assert open_project(str(tmp_path / "office.blend"))["origin"] == "created"
    assert mark() == {"origin": "created", "version": "1.0.0"}


def test_a_file_that_was_there_first_is_edited(tmp_path: Path) -> None:
    path = save_like_blender(tmp_path / "office" / "office.blend")
    assert open_project(str(path))["origin"] is None
    mark_scene("1.0.0")
    save_like_blender(path)
    assert open_project(str(path))["origin"] == "edited"


def test_an_older_project_with_a_manifest_is_created(tmp_path: Path) -> None:
    path = save_like_blender(tmp_path / "shop" / "shop.blend")
    record_save(path, "5.3.0")
    mark_scene("1.0.0")
    assert mark()["origin"] == "created"


def test_a_manifest_beside_a_loose_file_is_not_its_own(tmp_path: Path) -> None:
    save_like_blender(tmp_path / "office.blend")
    (tmp_path / "manifest.json").write_text("{}")
    mark_scene("1.0.0")
    assert mark()["origin"] == "edited"


def test_a_later_mark_keeps_the_origin_and_updates_the_version(tmp_path: Path) -> None:
    mark_scene("1.0.0")
    save_like_blender(tmp_path / "office.blend")
    mark_scene("1.1.0")
    assert mark() == {"origin": "created", "version": "1.1.0"}


def test_saving_in_place_does_not_mark_a_file(tmp_path: Path) -> None:
    path = save_like_blender(tmp_path / "office.blend")
    assert save_project() == {**UNMARKED, "name": "office", "path": str(path)}
    assert open_project(str(path))["origin"] is None


def test_a_copy_saved_as_a_project_keeps_the_origin(tmp_path: Path) -> None:
    save_like_blender(tmp_path / "office.blend")
    copy = tmp_path / "desk" / "desk.blend"
    assert save_project(str(copy), "1.0.0")["origin"] == "edited"
    record_save(copy, "5.3.0")
    mark_scene("1.0.0")
    assert mark()["origin"] == "edited"


def test_a_new_scene_takes_the_origin_of_the_file(tmp_path: Path) -> None:
    path = save_like_blender(tmp_path / "office" / "office.blend")
    mark_scene("1.0.0")
    record_save(path, "5.3.0")
    window: Any = bpy.context.window
    window.scene = bpy.data.scenes.new("second")
    assert "syren_info" not in bpy.context.scene
    assert current_project()["origin"] == "edited"
    mark_scene("1.0.0")
    assert mark()["origin"] == "edited"


def test_a_linked_scene_does_not_make_a_file_ours(tmp_path: Path) -> None:
    shop = tmp_path / "shop.blend"
    new_project(str(shop), "1.0.0")
    bpy.context.scene.name = "shop"
    save_project()
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    libraries: Any = bpy.data.libraries
    with libraries.load(str(shop), link=True) as (_, wanted):
        wanted.scenes = ["shop"]
    [linked] = [scene for scene in bpy.data.scenes if scene.library]
    assert "syren_info" in linked
    assert current_project()["origin"] is None


@pytest.mark.parametrize("value", ["mine", 3, {"version": "1.0.0"}, {"origin": "stolen"}])
def test_a_mark_that_someone_changed_by_hand_is_no_mark(value: Any) -> None:
    scene: Any = bpy.context.scene
    scene["syren_info"] = value
    assert current_project()["origin"] is None
