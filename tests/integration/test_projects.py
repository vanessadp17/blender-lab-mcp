import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from mcp.server.fastmcp import FastMCP

from syren.bridge.client import BlenderClient
from syren.config import Settings
from syren.mcp_server import create_server
from tests.mcp_helpers import call, write_phone

FRESH_SCENE = "import bpy\nbpy.ops.wm.read_homefile(use_factory_startup=True)\nresult = {}"


@pytest.fixture
def server(blender_client: BlenderClient, tmp_path: Path) -> Iterator[FastMCP]:
    blender_client.execute(FRESH_SCENE)
    yield create_server(Settings(), blender_client)
    blender_client.execute(FRESH_SCENE)


def test_new_project_is_empty_and_blender_still_answers(server: FastMCP, tmp_path: Path) -> None:
    failed, _ = call(server, "new_project", name="shop")
    assert failed
    failed, data = call(server, "new_project", name="shop", open_scene="discard")
    assert not failed
    path = tmp_path / "projects" / "shop" / "shop.blend"
    assert (data["name"], data["path"]) == ("shop", str(path))
    assert path.is_file()
    assert call(server, "list_objects")[1] == {"objects": []}
    failed, box = call(server, "create_object", name="table", size_mm=[1200, 750, 740])
    assert not failed
    assert box["dimensions_mm"] == pytest.approx([1200, 750, 740])


def test_a_project_survives_being_saved_left_and_reopened(server: FastMCP, tmp_path: Path) -> None:
    write_phone(tmp_path)
    failed, _ = call(
        server, "new_project", name="shop", open_scene="discard", default_profile="phone_one"
    )
    assert not failed
    _, box = call(server, "create_object", name="table", size_mm=[1200, 750, 740])
    failed, saved = call(server, "save_project")
    assert not failed
    assert not call(server, "new_project", name="other", open_scene="save")[0]
    failed, opened = call(server, "open_project", project="shop")
    assert not failed
    assert opened == saved
    assert opened["manifest"]["blender_version"].startswith("5.3")
    assert opened["manifest"]["default_profile"] == "phone_one"
    failed, table = call(server, "get_object", name="table")
    assert not failed
    assert table["dimensions_mm"] == pytest.approx(box["dimensions_mm"])


def test_leaving_a_project_with_save_keeps_its_last_changes(server: FastMCP) -> None:
    assert not call(server, "new_project", name="shop", open_scene="discard")[0]
    call(server, "create_object", name="table", size_mm=[1200, 750, 740])
    assert not call(server, "new_project", name="other", open_scene="save")[0]
    call(server, "create_object", name="lost", size_mm=[10, 10, 10])
    assert not call(server, "open_project", project="shop", open_scene="discard")[0]
    assert [o["name"] for o in call(server, "list_objects")[1]["objects"]] == ["table"]
    assert not call(server, "open_project", project="other", open_scene="discard")[0]
    assert call(server, "list_objects")[1] == {"objects": []}


def test_renders_and_datasets_go_to_the_folder_of_the_project(
    server: FastMCP, tmp_path: Path
) -> None:
    assert not call(server, "new_project", name="shop", open_scene="discard")[0]
    call(server, "create_object", name="crate", size_mm=[600, 600, 600], label="box")
    call(
        server,
        "create_camera",
        name="cam",
        optics={"focal_length_mm": 6.9, "sensor_width_mm": 9.6, "resolution_px": [64, 48]},
        location_mm=[0, -3000, 1000],
        aim={"target_name": "crate"},
    )
    failed, plain = call(server, "render_camera", samples=1)
    assert not failed
    shop = tmp_path / "out" / "shop"
    assert plain["image_path"] == str(shop / "0001.png")
    for number in (1, 2):
        failed, added = call(server, "render_camera", samples=1, dataset="crates")
        assert not failed
        assert (added["number"], added["labels"]) == (number, ["box"])
    assert sorted(p.name for p in (shop / "crates" / "masks").iterdir()) == [
        "shop_crates_img_1.png",
        "shop_crates_img_2.png",
    ]
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["shop"]


SAVE_FROM_THE_MENU = "import bpy\nbpy.ops.wm.save_mainfile()\nresult = {}"


def office(client: BlenderClient, tmp_path: Path) -> Path:
    """A normal file with Blender's default cube, saved without syren."""
    path = tmp_path / "office.blend"
    save = f"import bpy\nbpy.ops.wm.save_as_mainfile(filepath={str(path)!r})\nresult = {{}}"
    client.execute(save)
    return path


def reopened_origin(server: FastMCP, path: Path) -> str | None:
    failed, opened = call(server, "open_project", project=str(path), open_scene="discard")
    assert not failed
    return opened["origin"]


def test_a_project_is_known_after_it_is_moved_renamed_and_saved_from_the_menu(
    server: FastMCP, blender_client: BlenderClient, tmp_path: Path
) -> None:
    _, made = call(server, "new_project", name="shop", open_scene="discard")
    moved = tmp_path / "elsewhere" / "v2.blend"
    moved.parent.mkdir()
    shutil.copy(made["path"], moved)
    assert reopened_origin(server, moved) == "created"
    blender_client.execute(SAVE_FROM_THE_MENU)
    assert reopened_origin(server, moved) == "created"


def test_a_scene_built_with_tools_is_known_after_a_save_from_the_menu(
    server: FastMCP, blender_client: BlenderClient, tmp_path: Path
) -> None:
    assert not call(server, "move_object", name="Cube", location_mm=[1, 2, 3])[0]
    assert reopened_origin(server, office(blender_client, tmp_path)) == "created"


def test_a_normal_file_has_no_mark_after_tools_that_only_read(
    server: FastMCP, blender_client: BlenderClient, tmp_path: Path
) -> None:
    path = office(blender_client, tmp_path)
    assert reopened_origin(server, path) is None
    for tool, arguments in (
        ("list_objects", {}),
        ("get_object", {"name": "Cube"}),
        ("list_cameras", {}),
        ("render_camera", {"samples": 1, "engine": "workbench"}),
        ("save_project", {}),
    ):
        assert not call(server, tool, **arguments)[0]
    assert call(server, "move_object", name="ghost", location_mm=[1, 2, 3])[0]
    blender_client.execute(SAVE_FROM_THE_MENU)
    assert reopened_origin(server, path) is None


def test_a_normal_file_changed_by_a_tool_is_edited(
    server: FastMCP, blender_client: BlenderClient, tmp_path: Path
) -> None:
    path = office(blender_client, tmp_path)
    assert reopened_origin(server, path) is None
    assert not call(server, "move_object", name="Cube", location_mm=[1, 2, 3])[0]
    blender_client.execute(SAVE_FROM_THE_MENU)
    assert reopened_origin(server, path) == "edited"


CODE = "import bpy\nresult = {'objects': len(bpy.data.objects)}  # no newline"


@pytest.mark.parametrize(("changes_scene", "origin"), [(True, "edited"), (False, None)])
def test_code_marks_a_file_when_it_says_it_changes_the_scene(
    server: FastMCP,
    blender_client: BlenderClient,
    tmp_path: Path,
    changes_scene: bool,
    origin: str | None,
) -> None:
    path = office(blender_client, tmp_path)
    failed, ran = call(server, "execute_blender_code", code=CODE, changes_scene=changes_scene)
    assert not failed
    assert ran["result"] == {"objects": 3}
    blender_client.execute(SAVE_FROM_THE_MENU)
    assert reopened_origin(server, path) == origin
