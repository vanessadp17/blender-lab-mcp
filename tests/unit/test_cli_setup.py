import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from syren import cli, setup
from syren.cli import app
from syren.config import Settings
from syren.setup import AddOnState
from syren.steps import Steps

CONFIG = Path("config")
READY = AddOnState(
    version=setup.ADD_ON_VERSION, enabled=True, online_access=True, config_dir=CONFIG
)
MISSING = AddOnState(version=None, enabled=False, online_access=True, config_dir=CONFIG)


class Computer:
    """What setup finds and does, without a Blender or a Claude Code."""

    def __init__(self) -> None:
        self.state = READY
        self.claude: str | None = "claude"
        self.installed = 0
        self.registered = 0
        self.register_error: str | None = None
        self.bookmark: Path | None = None
        self.bookmark_error: str | None = None
        self.answers: dict[str, str] = {}
        self.folders: dict[str, str] = {}
        self.asked: list[str] = []
        self.warnings: list[str] = []

    def install(self, _blender: Path) -> AddOnState:
        self.installed += 1
        return READY.model_copy(update={"online_access": self.state.online_access})

    def register(self, _claude: Path, _command: list[str]) -> None:
        if self.register_error:
            raise ValueError(self.register_error)
        self.registered += 1

    def add_bookmark(self, config_dir: Path, folder: Path) -> None:
        assert config_dir == CONFIG
        if self.bookmark_error:
            raise PermissionError(self.bookmark_error)
        self.bookmark = folder

    def choose(
        self, title: str, _details: Any, choices: dict[str, str], *, warning: str = ""
    ) -> str:
        self.asked.append(title)
        self.warnings.append(warning)
        for part, answer in self.answers.items():
            if part in title:
                return answer
        return next(iter(choices))

    def folder(self, title: str, current: str) -> str:
        del self.answers["files"]
        return self.folders.get(title, current)


@pytest.fixture
def computer(monkeypatch: pytest.MonkeyPatch) -> Computer:
    fake = Computer()
    monkeypatch.setattr(setup, "find_blender", lambda _configured: Path("blender"))
    monkeypatch.setattr(setup, "blender_version", lambda _blender: "5.3.0")
    monkeypatch.setattr(setup, "read_state", lambda _blender: fake.state)
    monkeypatch.setattr(setup, "install_add_on", fake.install)
    monkeypatch.setattr(setup, "register_claude_code", fake.register)
    monkeypatch.setattr(setup, "is_bookmarked", lambda _config, folder: folder == fake.bookmark)
    monkeypatch.setattr(setup, "add_bookmark", fake.add_bookmark)
    monkeypatch.setattr(setup, "serve_command", lambda: ["syren", "mcp", "serve"])
    monkeypatch.setattr(cli.shutil, "which", lambda _name: fake.claude)
    monkeypatch.delenv("SYREN_PROJECTS_DIR")
    monkeypatch.delenv("SYREN_OUT_DIR")
    return fake


@pytest.fixture
def menus(computer: Computer, monkeypatch: pytest.MonkeyPatch) -> Computer:
    terminal = Steps.for_terminal

    def interactive() -> Steps:
        steps = terminal()
        return Steps(steps.console, steps.errors, plain=True, interactive=True)

    monkeypatch.setattr(cli.Steps, "for_terminal", interactive)
    monkeypatch.setattr(cli.Steps, "choose", computer.choose)
    monkeypatch.setattr(cli.Steps, "folder", computer.folder)
    return computer


def run(*args: str, **env: str) -> Result:
    return CliRunner().invoke(app, ["setup", *args], env=env)


def test_a_ready_computer_is_left_alone(computer: Computer, config_file: Path) -> None:
    result = run("--register")
    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines()[-1].startswith("Ready")
    assert computer.installed == 0
    assert computer.registered == 1
    assert not config_file.exists()


def test_without_a_terminal_installing_needs_the_yes_flag(computer: Computer) -> None:
    computer.state = MISSING
    result = run()
    assert result.exit_code == 1
    assert "--yes" in result.stderr
    assert computer.installed == 0


def test_yes_installs_without_asking(computer: Computer) -> None:
    computer.state = MISSING
    result = run("--yes")
    assert result.exit_code == 0
    assert computer.installed == 1


def test_without_a_flag_or_terminal_claude_code_is_not_changed(computer: Computer) -> None:
    result = run()
    assert result.exit_code == 0
    assert computer.registered == 0
    assert "claude mcp add --scope user syren -- syren mcp serve" in result.stdout
    assert "Almost ready" in result.stdout


def test_folder_flags_are_remembered(computer: Computer, config_file: Path, tmp_path: Path) -> None:
    result = run("--projects-dir", str(tmp_path / "p"), "--out-dir", str(tmp_path / "o"))
    assert result.exit_code == 0
    assert json.loads(config_file.read_text()) == {
        "projects_dir": str(tmp_path / "p"),
        "out_dir": str(tmp_path / "o"),
    }


def test_a_folder_that_the_environment_overrides_is_pointed_out(
    computer: Computer, tmp_path: Path
) -> None:
    result = run("--out-dir", str(tmp_path / "o"), SYREN_OUT_DIR=str(tmp_path / "other"))
    assert "SYREN_OUT_DIR" in result.stderr


def test_online_access_that_is_off_is_left_to_the_user(computer: Computer) -> None:
    computer.state = READY.model_copy(update={"online_access": False})
    result = run("--register")
    assert result.exit_code == 0
    assert "Allow Online Access" in result.stdout
    assert "Almost ready. One thing left: turn on online access" in result.stdout


def test_a_problem_is_shown_without_a_traceback(
    computer: Computer, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(_configured: Path | None) -> Path:
        raise ValueError("Blender was not found")

    monkeypatch.setattr(setup, "find_blender", missing)
    result = run()
    assert result.exit_code == 1
    assert "Blender was not found" in result.stderr
    assert "Traceback" not in result.output


def test_the_menus_install_and_register(menus: Computer) -> None:
    menus.state = MISSING
    result = run()
    assert result.exit_code == 0, result.output
    assert (menus.installed, menus.registered) == (1, 1)
    assert menus.bookmark == Settings().projects_dir
    assert len(menus.asked) == 4
    assert [text.startswith("Close Blender first") for text in menus.warnings] == [
        True,
        False,
        True,
        False,
    ]


def test_declining_changes_nothing_and_says_what_is_left(menus: Computer) -> None:
    menus.state = MISSING
    menus.answers = {"add-on": "no", "bookmark": "no", "Claude Code": "no"}
    result = run()
    assert result.exit_code == 0
    assert (menus.installed, menus.registered, menus.bookmark) == (0, 0, None)
    assert "Almost ready. Still to do: install the add-on, connect your AI client" in result.stdout


def test_flags_leave_nothing_to_ask(menus: Computer, tmp_path: Path) -> None:
    menus.state = MISSING
    folders = ("--projects-dir", str(tmp_path), "--out-dir", str(tmp_path))
    run("--yes", "--no-register", "--no-bookmark", *folders)
    assert menus.asked == []
    assert (menus.installed, menus.registered) == (1, 0)


@pytest.mark.parametrize(
    ("key", "title"), [("projects_dir", "Projects folder"), ("out_dir", "Renders folder")]
)
def test_a_folder_can_be_changed_in_the_menu(
    menus: Computer, config_file: Path, tmp_path: Path, key: str, title: str
) -> None:
    menus.answers = {"files": key}
    menus.folders = {title: str(tmp_path / "mine")}
    result = run()
    assert result.exit_code == 0, result.output
    assert json.loads(config_file.read_text()) == {key: str(tmp_path / "mine")}


def test_an_empty_or_same_folder_keeps_the_present_one(menus: Computer, config_file: Path) -> None:
    menus.answers = {"files": "out_dir"}
    menus.folders = {"Renders folder": " "}
    assert run().exit_code == 0
    assert not config_file.exists()


@pytest.mark.parametrize(
    "broken",
    [
        lambda computer: setattr(computer, "claude", None),
        lambda computer: setattr(computer, "register_error", "no access"),
    ],
)
def test_without_claude_code_the_command_is_printed(
    computer: Computer, broken: Callable[[Computer], None]
) -> None:
    broken(computer)
    result = run("--register")
    assert result.exit_code == 0
    assert result.stdout.splitlines()[-6:-1] == [
        "!       Connect your AI client",
        "        Claude Code:",
        "          claude mcp add --scope user syren -- syren mcp serve",
        "        Other clients:",
        '          command "syren", arguments ["mcp", "serve"]',
    ]


def test_a_printed_command_with_a_path_can_be_pasted(
    computer: Computer, monkeypatch: pytest.MonkeyPatch
) -> None:
    python = r"C:\Users\A Person\tools\python.exe"
    serve = [python, "-m", "syren", "mcp", "serve"]
    monkeypatch.setattr(setup, "serve_command", lambda: serve)
    lines = run().stdout.splitlines()
    assert f'          claude mcp add --scope user syren -- "{python}" -m syren mcp serve' in lines
    assert (
        r'          command "C:\\Users\\A Person\\tools\\python.exe", '
        'arguments ["-m", "syren", "mcp", "serve"]'
    ) in lines


def test_without_a_flag_or_terminal_no_bookmark_is_added(computer: Computer) -> None:
    result = run()
    assert result.exit_code == 0
    assert computer.bookmark is None


def test_the_bookmark_points_to_the_folder_given_in_the_same_run(
    computer: Computer, tmp_path: Path
) -> None:
    result = run("--bookmark", "--projects-dir", str(tmp_path / "p"))
    assert result.exit_code == 0, result.output
    assert computer.bookmark == tmp_path / "p"


def test_a_correct_bookmark_is_not_asked_about_again(menus: Computer) -> None:
    menus.bookmark = Settings().projects_dir
    run()
    assert not any("bookmark" in title for title in menus.asked)


def test_a_bookmark_that_cannot_be_written_does_not_stop_setup(computer: Computer) -> None:
    computer.bookmark_error = "no access"
    result = run("--bookmark", "--register")
    assert result.exit_code == 0, result.output
    assert "no access" in result.stdout
    assert computer.registered == 1
