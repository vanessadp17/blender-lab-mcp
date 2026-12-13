from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from syren import setup
from syren.cli import app
from syren.setup import AddOnState
from tests.unit.fake_blender import FakeBlender, error, ok

READY = AddOnState(
    version=setup.ADD_ON_VERSION, enabled=True, online_access=True, config_dir=Path("config")
)


def raising(message: str) -> Callable[..., None]:
    def fail(*_args: object) -> None:
        raise ValueError(message)

    return fail


@pytest.fixture
def healthy(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeBlender]:
    monkeypatch.setattr(setup, "find_blender", lambda _configured: Path("blender"))
    monkeypatch.setattr(setup, "blender_version", lambda _blender: "5.3.0")
    monkeypatch.setattr(setup, "read_state", lambda _blender: READY)
    with FakeBlender(ok({"blender_version": "5.3.0"})) as fake:
        monkeypatch.setenv("SYREN_BLENDER_HOST", "127.0.0.1")
        monkeypatch.setenv("SYREN_BLENDER_PORT", str(fake.port))
        yield fake


def doctor() -> Result:
    return CliRunner().invoke(app, ["doctor"])


def assert_failed(result: Result, *texts: str) -> None:
    assert result.exit_code == 1, result.output
    assert "run syren doctor again" in result.stdout
    assert "Traceback" not in result.output
    for text in texts:
        assert text in result.stderr


@pytest.mark.usefixtures("healthy")
def test_a_healthy_computer_passes_every_check() -> None:
    result = doctor()
    assert result.exit_code == 0, result.output
    assert result.stderr == ""
    assert result.stdout.count("ok ") == 4
    assert "Everything works" in result.stdout


def test_settings_that_cannot_be_read_name_the_file(config_file: Path) -> None:
    config_file.parent.mkdir()
    config_file.write_text("[]")
    assert_failed(doctor(), "Correct", str(config_file))


@pytest.mark.usefixtures("healthy")
def test_a_damaged_package_is_installed_again(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setup, "packaged_add_on", raising("does not match its checksum"))
    assert_failed(doctor(), "checksum", "uv tool install --reinstall syren")


def test_without_blender_the_connection_is_still_checked(
    healthy: FakeBlender, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(setup, "find_blender", raising("Blender was not found. Install it"))
    result = doctor()
    assert_failed(result, "Install it")
    assert len(healthy.requests) == 1


@pytest.mark.usefixtures("healthy")
def test_a_state_that_cannot_be_read_has_a_fix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setup, "read_state", raising("did not report its add-ons"))
    assert_failed(doctor(), "did not report its add-ons", "syren setup")


@pytest.mark.usefixtures("healthy")
@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"version": None, "enabled": False}, "not installed"),
        ({"version": "1.0.2"}, "1.0.2"),
        ({"enabled": False}, "turned off"),
    ],
)
def test_an_add_on_that_is_not_ready_is_fixed_by_setup(
    monkeypatch: pytest.MonkeyPatch, change: dict[str, object], problem: str
) -> None:
    monkeypatch.setattr(setup, "read_state", lambda _blender: READY.model_copy(update=change))
    assert_failed(doctor(), problem, "Close Blender, then run: syren setup")


@pytest.mark.usefixtures("healthy")
def test_online_access_that_is_off_is_no_failure_while_blender_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    off = READY.model_copy(update={"online_access": False})
    monkeypatch.setattr(setup, "read_state", lambda _blender: off)
    result = doctor()
    assert result.exit_code == 0, result.output
    assert "Allow Online Access" in result.stdout


@pytest.mark.usefixtures("healthy")
def test_a_blender_that_is_not_open_says_how_to_start_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYREN_BLENDER_PORT", "1")
    assert_failed(doctor(), "127.0.0.1:1", "Start Blender")


def test_an_open_blender_that_is_too_old_is_replaced(healthy: FakeBlender) -> None:
    healthy.respond = ok({"blender_version": "5.2.1"})
    assert_failed(doctor(), "5.2.1", "start Blender 5.3 or later")


@pytest.mark.parametrize(
    "respond",
    [
        error("no module named bpy"),
        ok({}),
        lambda _request: [b"HTTP/1.1 400 Bad Request\0"],
    ],
)
def test_an_answer_that_is_not_from_blender_points_at_the_port(
    healthy: FakeBlender, respond: Callable[[object], list[bytes]]
) -> None:
    healthy.respond = respond
    assert_failed(doctor(), str(healthy.port), "blender_port")
