from collections.abc import Iterator
from io import BytesIO, StringIO, TextIOWrapper

import pytest
from prompt_toolkit.application import create_app_session
from prompt_toolkit.data_structures import Size
from prompt_toolkit.input import PipeInput, create_pipe_input
from prompt_toolkit.output import ColorDepth, DummyOutput
from prompt_toolkit.output.vt100 import Vt100_Output
from rich.console import Console

from syren import steps as steps_module
from syren.steps import Steps

DOWN, ENTER = "\x1b[B", "\r"
LINE, DONE, TODO, FAILED = "\U00002502", "\U000025cf", "\U000025b2", "\U000025a0"


@pytest.fixture(autouse=True)
def pauses(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    taken: list[float] = []
    monkeypatch.setattr(steps_module, "sleep", taken.append, raising=False)
    return taken


@pytest.fixture
def keys() -> Iterator[PipeInput]:
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
        yield pipe


def drawn(*, plain: bool) -> tuple[Steps, StringIO]:
    text = StringIO()
    console = Console(file=text, width=60)
    return Steps(console, console, plain=plain, interactive=False), text


def show_all(steps: Steps) -> None:
    steps.start("Syren setup")
    with steps.working("Looking"):
        pass
    steps.done("Blender 5.3.0", "D:/[red]/blender.exe")
    steps.todo("Online access is off", "Turn it on")
    steps.failed("Add-on", "first\nsecond")
    steps.finish("Ready")


def test_steps_are_joined_by_a_line() -> None:
    steps, text = drawn(plain=False)
    show_all(steps)
    lines = text.getvalue().splitlines()
    assert f"{DONE}  Blender 5.3.0" in lines
    assert f"{LINE}  D:/[red]/blender.exe" in lines
    assert f"{TODO}  Online access is off" in lines
    assert f"{FAILED}  Add-on" in lines
    assert f"{LINE}  second" in lines
    body = lines[lines.index("\U0000250c  Syren setup") : lines.index("\U00002514  Ready")]
    assert "" not in body


def test_plain_steps_are_ascii_and_start_with_a_word() -> None:
    steps, text = drawn(plain=True)
    show_all(steps)
    assert text.getvalue().isascii()
    assert text.getvalue().splitlines() == [
        "Syren setup",
        "ok      Blender 5.3.0",
        "        D:/[red]/blender.exe",
        "!       Online access is off",
        "        Turn it on",
        "failed  Add-on",
        "        first",
        "        second",
        "Ready",
    ]


@pytest.mark.parametrize(("plain", "expected"), [(False, [0.5] * 4), (True, [])])
def test_only_drawn_steps_are_half_a_second_apart(
    pauses: list[float], plain: bool, expected: list[float]
) -> None:
    steps, _ = drawn(plain=plain)
    show_all(steps)
    assert pauses == expected


def test_a_long_path_is_not_broken() -> None:
    steps, text = drawn(plain=True)
    steps.done("Blender", "x" * 200)
    assert "x" * 200 in text.getvalue()


def test_a_captured_output_is_plain_and_asks_nothing() -> None:
    steps = Steps.for_terminal()
    assert steps.plain
    assert not steps.interactive


@pytest.mark.parametrize(("encoding", "plain"), [("utf-8", False), ("cp1252", True)])
def test_a_terminal_is_drawn_on_only_when_it_has_the_signs(
    monkeypatch: pytest.MonkeyPatch, encoding: str, plain: bool
) -> None:
    terminal = TextIOWrapper(BytesIO(), encoding=encoding)
    monkeypatch.setattr(terminal, "isatty", lambda: True)
    monkeypatch.setattr("sys.stdout", terminal)
    monkeypatch.setattr("sys.stdin", terminal)
    steps = Steps.for_terminal()
    assert steps.plain is plain
    assert steps.interactive is not plain


@pytest.mark.parametrize(("pressed", "expected"), [(ENTER, "keep"), (DOWN + ENTER, "change")])
def test_a_menu_returns_the_chosen_value(keys: PipeInput, pressed: str, expected: str) -> None:
    steps, _ = drawn(plain=False)
    keys.send_text(pressed)
    choices = {"keep": "Keep these folders", "change": "Change them"}
    assert steps.choose("Where?", ["here"], choices) == expected


@pytest.mark.parametrize(("pressed", "expected"), [(ENTER, True), (DOWN + ENTER, False)])
def test_consent_is_a_menu(keys: PipeInput, pressed: str, expected: bool) -> None:
    steps, _ = drawn(plain=False)
    keys.send_text(pressed)
    assert steps.consent("Install?", "Close Blender first") is expected


def test_a_menu_has_grey_details_and_a_yellow_warning() -> None:
    steps, _ = drawn(plain=False)
    screen = StringIO()
    size = Size(rows=20, columns=60)
    output = Vt100_Output(screen, lambda: size, default_color_depth=ColorDepth.DEPTH_4_BIT)
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=output):
        pipe.send_text(ENTER)
        steps.consent("Install?", "In Blender", warning="Close it first")
    shown = screen.getvalue()
    grey, yellow = "\x1b[0;90m", "\x1b[0;33m"
    assert f"{grey}{LINE}  In Blender" in shown
    assert f"{grey}{LINE}  {yellow}{TODO} Close it first" in shown
    assert f"{grey}{LINE}\x1b" in shown
    assert shown.index("Install?") < shown.index("In Blender") < shown.index("Yes")


@pytest.mark.parametrize(("typed", "expected"), [("", "start"), ("/more", "start/more")])
def test_a_folder_is_typed_from_the_present_one(keys: PipeInput, typed: str, expected: str) -> None:
    steps, _ = drawn(plain=False)
    keys.send_text(typed + ENTER)
    assert steps.folder("Projects folder", "start") == expected


def test_leaving_a_menu_stops_the_command(keys: PipeInput) -> None:
    steps, _ = drawn(plain=False)
    keys.send_text("\x03")
    with pytest.raises(KeyboardInterrupt):
        steps.consent("Install?")
