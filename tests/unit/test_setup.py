import json
import sys
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired
from typing import Any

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


ZIP_VERSION = setup.ADD_ON_VERSION


class FakeRun:
    """Stands in for Blender. Installing sets the state to after_install."""

    def __init__(self, version: str = "5.3.0") -> None:
        self.version = version
        self.state: dict[str, Any] = {"version": None, "enabled": False, "online_access": True}
        self.after_install: dict[str, Any] = {"version": ZIP_VERSION, "enabled": True}
        self.calls: list[list[str]] = []

    def __call__(self, command: list[str], **_kwargs: object) -> CompletedProcess[str]:
        self.calls.append(command)
        if "--version" in command:
            return CompletedProcess(command, 0, f"Blender {self.version}\n\tbuild date: x\n", "")
        if "install-file" in command:
            self.state |= self.after_install
            return CompletedProcess(command, 0, "install output\n", "")
        text = f"noise\n{setup.STATE_MARK}{json.dumps(self.state)}\nBlender quit\n"
        return CompletedProcess(command, 0, text, "")

    @property
    def installs(self) -> list[list[str]]:
        return [command for command in self.calls if "install-file" in command]


@pytest.fixture
def blender(monkeypatch: pytest.MonkeyPatch) -> FakeRun:
    fake = FakeRun()
    monkeypatch.setattr(setup.subprocess, "run", fake)
    return fake


BLENDER = Path("blender")


def test_blender_version_is_read(blender: FakeRun) -> None:
    assert setup.blender_version(BLENDER) == "5.3.0"


@pytest.mark.parametrize("version", ["4.5.2", "5.2.9"])
def test_an_older_blender_is_refused(blender: FakeRun, version: str) -> None:
    blender.version = version
    with pytest.raises(ValueError, match=f"{version}.*5.3"):
        setup.blender_version(BLENDER)


def test_a_later_blender_is_accepted(blender: FakeRun) -> None:
    blender.version = "5.10.0"
    assert setup.blender_version(BLENDER) == "5.10.0"


def test_a_program_that_is_not_blender_is_refused(
    blender: FakeRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        setup.subprocess, "run", lambda command, **_: CompletedProcess(command, 0, "hello", "")
    )
    with pytest.raises(ValueError, match="hello"):
        setup.blender_version(BLENDER)


def test_a_blender_that_hangs_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    def hang(command: list[str], **_kwargs: object) -> None:
        raise TimeoutExpired(command, 1)

    monkeypatch.setattr(setup.subprocess, "run", hang)
    with pytest.raises(ValueError, match="did not finish"):
        setup.blender_version(BLENDER)


def test_the_state_is_found_between_the_other_output(blender: FakeRun) -> None:
    state = setup.read_state(BLENDER)
    assert state == setup.AddOnState(version=None, enabled=False, online_access=True)
    assert not state.ready


def test_a_blender_that_reports_no_state_shows_its_output(
    blender: FakeRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        setup.subprocess, "run", lambda command, **_: CompletedProcess(command, 0, "", "broken")
    )
    with pytest.raises(ValueError, match="broken"):
        setup.read_state(BLENDER)


def test_the_add_on_is_installed_and_read_back(blender: FakeRun) -> None:
    assert setup.install_add_on(BLENDER).ready
    (command,) = blender.installs
    assert Path(command[-1]).is_file()


@pytest.mark.parametrize("result", [{"version": None}, {"version": "1.0.2"}, {"enabled": False}])
def test_an_install_that_changes_nothing_is_an_error_though_blender_exits_with_0(
    blender: FakeRun, result: dict[str, Any]
) -> None:
    blender.after_install |= result
    with pytest.raises(ValueError, match="install output"):
        setup.install_add_on(BLENDER)


def test_a_changed_add_on_is_never_installed(
    blender: FakeRun, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "SHA256SUMS").write_text("0" * 64 + "  mcp.zip\r\n")
    (tmp_path / "mcp.zip").write_bytes(b"changed")
    monkeypatch.setattr(setup, "ADD_ON_DIR", tmp_path)
    with pytest.raises(ValueError, match="checksum"):
        setup.install_add_on(BLENDER)
    assert not blender.installs
