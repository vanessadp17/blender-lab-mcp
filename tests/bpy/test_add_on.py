from collections.abc import Iterator
from pathlib import Path

import bpy
import pytest

from syren.blender_side.add_on import add_on_state


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[str]:
    repos = bpy.context.preferences.extensions.repos
    made = repos.new(name="Syren test", module="syren_test", custom_directory=str(tmp_path))
    yield made.module
    repos.remove(made)


def test_an_add_on_that_was_never_installed_has_no_version(repo: str) -> None:
    state = add_on_state(repo=repo, name="mcp")
    assert state["version"] is None
    assert state["enabled"] is False
    assert state["online_access"] is bpy.app.online_access
    assert state["config_dir"] == bpy.utils.user_resource("CONFIG")


def test_an_unknown_repository_has_no_version() -> None:
    assert add_on_state(repo="nowhere", name="mcp")["version"] is None


def test_the_installed_version_is_read_from_the_manifest(repo: str, tmp_path: Path) -> None:
    (tmp_path / "mcp").mkdir()
    (tmp_path / "mcp" / "blender_manifest.toml").write_text('id = "mcp"\nversion = "1.0.3"\n')
    state = add_on_state(repo=repo, name="mcp")
    assert state["version"] == "1.0.3"
    assert state["enabled"] is False
