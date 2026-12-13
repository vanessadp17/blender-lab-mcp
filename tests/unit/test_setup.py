import sys
from pathlib import Path

import pytest

from syren import setup
from syren.config import Settings


def touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    return path


@pytest.fixture
def usual(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "usual"
    monkeypatch.setattr(setup, "USUAL_PLACES", {sys.platform: ((folder, "Blender */blender"),)})
    monkeypatch.setattr(setup.shutil, "which", lambda _name: None)
    return folder


def test_blender_bin_is_used_before_the_path(
    usual: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    touch(usual / "Blender 5.3" / "blender")
    monkeypatch.setattr(setup.shutil, "which", lambda _name: "elsewhere")
    mine = touch(tmp_path / "mine" / "blender")
    monkeypatch.setenv("SYREN_BLENDER_BIN", str(mine))
    assert setup.find_blender(Settings().blender_bin) == mine


def test_a_blender_bin_that_is_gone_is_not_replaced_by_another(usual: Path, tmp_path: Path) -> None:
    touch(usual / "Blender 5.3" / "blender")
    with pytest.raises(ValueError, match="blender_bin"):
        setup.find_blender(tmp_path / "gone")


def test_the_path_is_searched_before_the_usual_places(
    usual: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    touch(usual / "Blender 5.3" / "blender")
    monkeypatch.setattr(setup.shutil, "which", lambda name: f"on_path/{name}")
    assert setup.find_blender(None) == Path("on_path/blender")


def test_the_newest_version_in_the_usual_places_wins(usual: Path) -> None:
    for version in ("5.3", "5.10", "4.5"):
        touch(usual / f"Blender {version}" / "blender")
    assert setup.find_blender(None) == usual / "Blender 5.10" / "blender"


def test_no_blender_explains_how_to_set_its_place(usual: Path) -> None:
    with pytest.raises(ValueError, match="syren config set blender_bin"):
        setup.find_blender(None)


def test_every_system_has_usual_places() -> None:
    assert set(setup.USUAL_PLACES) == {"win32", "darwin", "linux"}
