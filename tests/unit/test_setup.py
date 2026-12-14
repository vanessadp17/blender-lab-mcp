import json
import os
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
    with pytest.raises(ValueError, match="syren config set blender_bin"):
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


@pytest.mark.parametrize(
    ("system", "install", "example"),
    [
        ("win32", "winget install", "blender.exe"),
        ("darwin", "brew install --cask blender", "Blender.app/Contents/MacOS/Blender"),
        ("linux", "snap install blender --classic", "/opt/"),
        ("freebsd", "https://www.blender.org/download/", "/opt/"),
    ],
)
def test_a_missing_blender_is_explained_for_the_system_it_is_missing_on(
    monkeypatch: pytest.MonkeyPatch, system: str, install: str, example: str
) -> None:
    monkeypatch.setattr(setup.sys, "platform", system)
    monkeypatch.setattr(setup, "USUAL_PLACES", {})
    monkeypatch.setattr(setup.shutil, "which", lambda _name: None)
    with pytest.raises(ValueError, match="Blender was not found") as caught:
        setup.find_blender(None)
    text = str(caught.value)
    assert install in text
    assert example in text
    assert [other for other in ("winget", "brew", "snap") if other in text] == [
        word for word in ("winget", "brew", "snap") if word in install
    ]


def test_a_flatpak_is_used_when_there_is_no_other_blender(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    places = [pattern for _, pattern in setup.USUAL_PLACES["linux"]]
    assert places.count("org.blender.Blender") == 2
    exports, opt = tmp_path / "exports", tmp_path / "opt"
    monkeypatch.setattr(
        setup,
        "USUAL_PLACES",
        {sys.platform: ((opt, "blender*/blender"), (exports, "org.blender.Blender"))},
    )
    monkeypatch.setattr(setup.shutil, "which", lambda _name: None)
    flatpak = touch(exports / "org.blender.Blender")
    assert setup.find_blender(None) == flatpak
    other = touch(opt / "blender-5.3" / "blender")
    assert setup.find_blender(None) == other


ZIP_VERSION = setup.ADD_ON_VERSION


class FakeRun:
    """Stands in for Blender. Installing sets the state to after_install."""

    def __init__(self, version: str = "5.3.0") -> None:
        self.version = version
        self.state: dict[str, Any] = {
            "version": None,
            "enabled": False,
            "online_access": True,
            "config_dir": "config",
        }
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
    with pytest.raises(ValueError, match=r"hello.*syren config set blender_bin"):
        setup.blender_version(BLENDER)


def test_a_blender_that_hangs_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    def hang(command: list[str], **_kwargs: object) -> None:
        raise TimeoutExpired(command, 1)

    monkeypatch.setattr(setup.subprocess, "run", hang)
    with pytest.raises(ValueError, match="did not finish"):
        setup.blender_version(BLENDER)


def test_a_blender_that_cannot_be_used_says_how_to_choose_another(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(_command: list[str], **_kwargs: object) -> None:
        raise PermissionError("no access")

    monkeypatch.setattr(setup.subprocess, "run", refuse)
    with pytest.raises(ValueError, match=r"no access.*syren config set blender_bin"):
        setup.blender_version(BLENDER)


def test_the_state_is_found_between_the_other_output(blender: FakeRun) -> None:
    state = setup.read_state(BLENDER)
    assert state == setup.AddOnState(
        version=None, enabled=False, online_access=True, config_dir=Path("config")
    )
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


@pytest.fixture
def script_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    own, shared = tmp_path / "own", tmp_path / "shared"
    for folder in (own, shared):
        folder.mkdir()
    monkeypatch.setattr(setup.sys, "executable", str(own / "python"))
    monkeypatch.setattr(setup, "WINDOWS", False)
    monkeypatch.setenv("PATH", f"{own}{os.pathsep}{shared}")
    return own, shared


@pytest.fixture
def windows(script_dirs: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    monkeypatch.setattr(setup, "WINDOWS", True)
    return script_dirs


def program(folder: Path, name: str) -> None:
    path = folder / (f"{name}.exe" if sys.platform == "win32" else name)
    path.touch(mode=0o755)


def test_an_installed_syren_is_registered_by_its_name(script_dirs: tuple[Path, Path]) -> None:
    own, shared = script_dirs
    program(own, "syren")
    program(shared, "syren")
    program(shared, "uvx")
    assert setup.serve_command() == ["syren", "mcp", "serve"]


def test_a_temporary_syren_is_registered_through_uvx(script_dirs: tuple[Path, Path]) -> None:
    own, shared = script_dirs
    program(own, "syren")
    program(shared, "uvx")
    assert setup.serve_command() == ["uvx", "syren", "mcp", "serve"]


def test_without_uvx_the_name_is_all_there_is(script_dirs: tuple[Path, Path]) -> None:
    program(script_dirs[0], "syren")
    assert setup.serve_command() == ["syren", "mcp", "serve"]


def test_windows_starts_the_installed_syren_through_python(
    windows: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    own, shared = windows
    program(shared, "syren")
    monkeypatch.setattr(setup.sys, "argv", [str(shared / "syren"), "setup"])
    assert setup.serve_command() == [str(own / "python"), "-m", "syren", "mcp", "serve"]


def test_windows_starts_a_syren_that_is_not_on_the_path_through_python(
    windows: tuple[Path, Path],
) -> None:
    program(windows[0], "syren")
    assert setup.serve_command() == [str(windows[0] / "python"), "-m", "syren", "mcp", "serve"]


def test_windows_keeps_the_name_of_a_syren_installed_elsewhere(
    windows: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    own, shared = windows
    program(shared, "syren")
    monkeypatch.setattr(setup.sys, "argv", [str(own / "syren"), "setup"])
    assert setup.serve_command() == ["syren", "mcp", "serve"]


def test_windows_registers_a_temporary_syren_through_uvx(windows: tuple[Path, Path]) -> None:
    program(windows[1], "uvx")
    assert setup.serve_command() == ["uvx", "syren", "mcp", "serve"]


SERVE = ["syren", "mcp", "serve"]
ADD = ["claude", "mcp", "add", "--scope", "user", "syren", "--", *SERVE]
GET = ["claude", "mcp", "get", "syren"]
REMOVE = ["claude", "mcp", "remove", "--scope", "user", "syren"]


class FakeClaude:
    """Stands in for Claude Code, with the registration it already holds."""

    def __init__(self, held: str | None) -> None:
        self.held = held
        self.calls: list[list[str]] = []

    def __call__(self, command: list[str], **_kwargs: object) -> CompletedProcess[str]:
        self.calls.append(command)
        if command == ADD and self.held is not None:
            return CompletedProcess(
                command, 1, "", "MCP server syren already exists in user config"
            )
        if command == REMOVE:
            self.held = None
        return CompletedProcess(command, 0, self.held or "", "")


def registered(monkeypatch: pytest.MonkeyPatch, held: str | None) -> list[list[str]]:
    claude = FakeClaude(held)
    monkeypatch.setattr(setup.subprocess, "run", claude)
    setup.register_claude_code(Path("claude"), SERVE)
    return claude.calls


def test_claude_code_is_registered(monkeypatch: pytest.MonkeyPatch) -> None:
    assert registered(monkeypatch, None) == [ADD]


@pytest.mark.parametrize("arguments", ["mcp serve", "syren mcp serve", "run syren serve"])
def test_any_other_registration_is_kept(monkeypatch: pytest.MonkeyPatch, arguments: str) -> None:
    held = f"syren:\n  Command: syren\n  Args: {arguments}\n"
    assert registered(monkeypatch, held) == [ADD, GET]


@pytest.mark.parametrize("arguments", ["serve", "syren serve"])
def test_a_registration_of_the_old_command_is_replaced(
    monkeypatch: pytest.MonkeyPatch, arguments: str
) -> None:
    held = f"syren:\n  Command: syren\n  Args: {arguments}\n"
    assert registered(monkeypatch, held) == [ADD, GET, REMOVE, ADD]


def test_an_old_registration_with_settings_is_left_to_the_user(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    held = "syren:\n  Args: serve\n  Environment:\n    SYREN_OUT_DIR=D:/x\n"
    with pytest.raises(ValueError, match="syren mcp serve"):
        registered(monkeypatch, held)


THROUGH_PYTHON = ["C:/tools/python.exe", "-m", "syren", "mcp", "serve"]


def replaced(monkeypatch: pytest.MonkeyPatch, held: str, serve: list[str]) -> bool:
    calls: list[list[str]] = []

    def claude(command: list[str], **_kwargs: object) -> CompletedProcess[str]:
        calls.append(command)
        if command[2] == "add" and REMOVE not in calls:
            return CompletedProcess(command, 1, "", "already exists in user config")
        return CompletedProcess(command, 0, held, "")

    monkeypatch.setattr(setup.subprocess, "run", claude)
    setup.register_claude_code(Path("claude"), serve)
    return calls[-1][-len(serve) :] == serve and REMOVE in calls


LAUNCHER = "syren:\n  Command: syren\n  Args: mcp serve\n"


def test_a_registration_that_locks_the_launcher_is_replaced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert replaced(monkeypatch, LAUNCHER, THROUGH_PYTHON)
    assert not replaced(monkeypatch, LAUNCHER, SERVE)
    with_settings = LAUNCHER + "  Environment:\n    SYREN_OUT_DIR=D:/x\n"
    assert not replaced(monkeypatch, with_settings, THROUGH_PYTHON)


def test_a_registration_of_a_python_that_is_gone_is_replaced(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    python = tmp_path / "with space" / "python.exe"
    held = f"syren:\n  Command: {python}\n  Args: -m syren mcp serve\n"
    assert replaced(monkeypatch, held, THROUGH_PYTHON)
    python.parent.mkdir()
    python.touch()
    assert not replaced(monkeypatch, held, THROUGH_PYTHON)


def test_a_failed_registration_shows_why(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        setup.subprocess, "run", lambda command, **_: CompletedProcess(command, 1, "", "no access")
    )
    with pytest.raises(ValueError, match="no access"):
        setup.register_claude_code(Path("claude"), SERVE)


@pytest.fixture
def bookmarks(tmp_path: Path) -> Path:
    path = tmp_path / "config" / "bookmarks.txt"
    path.parent.mkdir()
    return path


def test_the_first_bookmark_makes_its_file_and_folder(tmp_path: Path) -> None:
    config_dir, folder = tmp_path / "new" / "config", tmp_path / "Scenes"
    assert not setup.is_bookmarked(config_dir, folder)
    setup.add_bookmark(config_dir, folder)
    assert setup.is_bookmarked(config_dir, folder)
    assert folder.is_dir()
    text = (config_dir / "bookmarks.txt").read_text(encoding="utf-8")
    assert text == f"[Bookmarks]\n!Syren\n{folder}\n"


def test_other_bookmarks_and_recent_folders_are_kept(bookmarks: Path, tmp_path: Path) -> None:
    kept = "[Bookmarks]\n!Own\n/a/Syren/\n/b/Caf\U000000e9\n"
    recent = "[Recent]\n/c/Syren\n"
    bookmarks.write_text(kept + recent, encoding="utf-8")
    setup.add_bookmark(bookmarks.parent, tmp_path)
    assert bookmarks.read_text(encoding="utf-8") == f"{kept}!Syren\n{tmp_path}\n{recent}"


# Blender leaves out a name that is the same as the folder name, and adds a separator
@pytest.mark.parametrize("old", ["!Syren\n/old/Scenes\n", "/old/Syren/\n", "/old/Syren"])
def test_a_changed_folder_replaces_our_bookmark(bookmarks: Path, tmp_path: Path, old: str) -> None:
    bookmarks.write_text(f"[Bookmarks]\n{old}")
    assert not setup.is_bookmarked(bookmarks.parent, tmp_path)
    for _ in range(2):
        setup.add_bookmark(bookmarks.parent, tmp_path)
    assert bookmarks.read_text() == f"[Bookmarks]\n!Syren\n{tmp_path}\n"


def test_our_bookmark_is_recognised_after_blender_saved_it(bookmarks: Path, tmp_path: Path) -> None:
    folder = tmp_path / "Syren"
    bookmarks.write_text(f"[Bookmarks]\n{folder}{os.sep}\n[Recent]\n")
    assert setup.is_bookmarked(bookmarks.parent, folder)


def test_a_folder_the_user_bookmarked_is_not_added_twice(bookmarks: Path, tmp_path: Path) -> None:
    own = f"[Bookmarks]\n!Mine\n{tmp_path}\n"
    bookmarks.write_text(own + "!Syren\n/old\n")
    assert not setup.is_bookmarked(bookmarks.parent, tmp_path)
    setup.add_bookmark(bookmarks.parent, tmp_path)
    assert bookmarks.read_text() == own
    assert setup.is_bookmarked(bookmarks.parent, tmp_path)
