from pathlib import Path

from syren.dataset.layout_writer import FIELDS
from tests.mcp_helpers import call, call_text, server_for


def test_list_layouts_explains_every_field(tmp_path: Path) -> None:
    failed, data = call(server_for(1, tmp_path), "list_layouts")
    assert not failed
    assert [entry["name"] for entry in data["layouts"]] == ["hf_flat", "yolo_detect"]
    named = [name for fields in data["fields"].values() for name in fields]
    assert sorted(named) == sorted(FIELDS)
    assert all(about for fields in data["fields"].values() for about in fields.values())


def test_a_layout_can_be_tried_and_saved_without_blender(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    draft = {"extends": "yolo_detect", "name": "{#:05d}"}
    _, shown = call(server, "preview_layout", layout=draft)
    assert "labels/val/00003.txt" in shown["contents"]
    failed, saved = call(server, "save_layout", name="mine", layout=draft)
    assert not failed
    assert Path(saved["path"]).is_file()
    _, again = call(server, "preview_layout", layout="mine")
    assert again == shown
    failed, text = call_text(server, "save_layout", name="mine", layout=draft)
    assert failed
    assert "replace" in text


def test_instructions_mention_the_layout_tools(tmp_path: Path) -> None:
    text = server_for(1, tmp_path).instructions or ""
    assert all(tool in text for tool in ("list_layouts", "preview_layout", "save_layout"))
