import json
import subprocess
from pathlib import Path

import pytest

from syren import setup
from syren.config import Settings


@pytest.mark.usefixtures("blender_client")
def test_the_add_on_installs_into_an_empty_blender_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BLENDER_USER_RESOURCES", str(tmp_path / "profile"))
    blender = setup.find_blender(Settings().blender_bin)
    assert setup.blender_version(blender).startswith("5.3")
    assert setup.read_state(blender).version is None
    assert setup.install_add_on(blender).ready
    assert setup.install_add_on(blender).ready


READ_BOOKMARKS = """
import json
import bpy
area = bpy.context.window_manager.windows[0].screen.areas[0]
area.ui_type = "FILES"
found = [(entry.name, entry.path) for entry in area.spaces.active.bookmarks]
print("BOOKMARKS " + json.dumps(found))
"""


def shown_bookmarks(blender: Path) -> list[tuple[str, Path]]:
    done = subprocess.run(
        [str(blender), "--background", "--python-expr", READ_BOOKMARKS],
        capture_output=True,
        encoding="utf-8",
        timeout=setup.TIMEOUT_S,
        check=True,
    )
    (line,) = [line for line in done.stdout.splitlines() if line.startswith("BOOKMARKS ")]
    return [(name, Path(path)) for name, path in json.loads(line.removeprefix("BOOKMARKS "))]


@pytest.mark.usefixtures("blender_client")
def test_blender_shows_one_syren_bookmark_beside_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BLENDER_USER_RESOURCES", str(tmp_path / "profile"))
    blender = setup.find_blender(Settings().blender_bin)
    config_dir = setup.read_state(blender).config_dir
    config_dir.mkdir(parents=True, exist_ok=True)
    own = tmp_path / "mine"
    (config_dir / "bookmarks.txt").write_text(f"[Bookmarks]\n!Own\n{own}\n[Recent]\n{own}\n")
    for folder in (tmp_path / "Syren", tmp_path / "Sc\U000000e8nes"):
        setup.add_bookmark(config_dir, folder)
        assert shown_bookmarks(blender) == [("Own", own), ("Syren", folder)]
