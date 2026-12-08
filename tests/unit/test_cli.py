from typing import Any

import pytest
from typer.testing import CliRunner

from blender_lab import __version__, cli
from blender_lab.cli import app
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
