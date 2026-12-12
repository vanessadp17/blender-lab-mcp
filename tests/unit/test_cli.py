import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from blender_lab import __version__, cli
from blender_lab.cli import app
from blender_lab.config import Settings
from tests.unit.fake_blender import FakeBlender, ok

runner = CliRunner()


class DummyServer:
    ran = False

    def run(self) -> None:
        DummyServer.ran = True


@pytest.fixture(autouse=True)
def dummy_server(monkeypatch: pytest.MonkeyPatch) -> None:
    DummyServer.ran = False
    monkeypatch.setattr(cli, "create_server", lambda *_args, **_kwargs: DummyServer())


def invoke_serve(port: int) -> Any:
    return runner.invoke(app, ["serve"], env={"BLAB_BLENDER_PORT": str(port)})


def test_version_prints_package_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_serve_warns_on_stderr_when_blender_is_down_but_still_serves() -> None:
    result = invoke_serve(1)
    assert result.exit_code == 0
    assert "blender" in result.stderr.lower()
    assert result.stdout == ""
    assert DummyServer.ran


def test_serve_is_quiet_when_blender_is_reachable() -> None:
    with FakeBlender(ok({"blender_version": "5.3.0"})) as fake:
        result = invoke_serve(fake.port)
    assert result.exit_code == 0
    assert result.stderr == ""
    assert DummyServer.ran


def test_config_set_is_remembered(config_file: Path) -> None:
    result = runner.invoke(app, ["config", "set", "blender_port", "4321"])
    assert result.exit_code == 0
    assert "restart" in result.stdout
    assert json.loads(config_file.read_text()) == {"blender_port": 4321}
    assert Settings().blender_port == 4321


def test_config_set_keeps_the_other_values(config_file: Path) -> None:
    runner.invoke(app, ["config", "set", "blender_port", "4321"])
    runner.invoke(app, ["config", "set", "blender_host", "studio"])
    assert json.loads(config_file.read_text()) == {"blender_port": 4321, "blender_host": "studio"}


def test_config_set_stores_a_relative_folder_as_absolute(
    config_file: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["config", "set", "out_dir", "renders"])
    assert json.loads(config_file.read_text()) == {"out_dir": str(tmp_path / "renders")}


@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [("colour", "red", "out_dir"), ("blender_port", "fast", "blender_port")],
)
def test_config_set_refuses_unknown_keys_and_bad_values(
    config_file: Path, key: str, value: str, expected: str
) -> None:
    result = runner.invoke(app, ["config", "set", key, value])
    assert result.exit_code == 2
    assert expected in result.stderr
    assert not config_file.exists()


def test_config_set_warns_when_the_environment_wins() -> None:
    result = runner.invoke(
        app, ["config", "set", "blender_port", "4321"], env={"BLAB_BLENDER_PORT": "1234"}
    )
    assert result.exit_code == 0
    assert "BLAB_BLENDER_PORT" in result.stderr


def test_config_set_can_replace_a_bad_stored_value(config_file: Path) -> None:
    config_file.parent.mkdir()
    config_file.write_text('{"blender_port": "fast"}')
    assert runner.invoke(app, ["config", "set", "blender_port", "4321"]).exit_code == 0
    assert Settings().blender_port == 4321


def test_config_unset_goes_back_to_the_default(config_file: Path) -> None:
    runner.invoke(app, ["config", "set", "blender_port", "4321"])
    assert runner.invoke(app, ["config", "unset", "blender_port"]).exit_code == 0
    assert json.loads(config_file.read_text()) == {}
    assert Settings().blender_port == 9876


def test_config_unset_refuses_a_key_that_is_not_stored() -> None:
    result = runner.invoke(app, ["config", "unset", "blender_port"])
    assert result.exit_code == 2
    assert "blender_port" in result.stderr


def test_config_show_prints_the_file_and_the_values_in_use(config_file: Path) -> None:
    result = runner.invoke(app, ["config", "show"], env={"BLAB_BLENDER_PORT": "1234"})
    assert result.exit_code == 0
    lines = result.stdout.splitlines()
    assert lines[0] == f"# {config_file}"
    assert "blender_port = 1234" in lines
    assert "blender_host = localhost" in lines
