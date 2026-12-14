import json
from importlib.metadata import distribution
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from typer.testing import CliRunner

from syren import __version__, cli
from syren.cli import app
from syren.config import Settings
from syren.dataset.layouts import custom_dir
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
    return runner.invoke(app, ["mcp", "serve"], env={"SYREN_BLENDER_PORT": str(port)})


def test_the_package_installs_one_command_with_its_own_name() -> None:
    (command,) = distribution("syren").entry_points
    assert command.name == "syren"
    assert command.load() is app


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


def test_the_old_serve_command_is_gone() -> None:
    assert runner.invoke(app, ["serve"]).exit_code == 2
    assert "serve" not in runner.invoke(app, ["--help"]).stdout
    assert "serve" in runner.invoke(app, ["mcp", "--help"]).stdout


def test_a_person_who_starts_the_server_is_told_what_it_waits_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "_started_by_hand", lambda: True)
    with FakeBlender(ok({"blender_version": "5.3.0"})) as fake:
        result = invoke_serve(fake.port)
    assert "Waiting for an AI client" in result.stderr
    assert result.stdout == ""


def test_config_set_is_remembered(config_file: Path) -> None:
    result = runner.invoke(app, ["config", "set", "blender_port", "4321"])
    assert result.exit_code == 0
    assert "restart syren mcp serve" in result.stdout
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
        app, ["config", "set", "blender_port", "4321"], env={"SYREN_BLENDER_PORT": "1234"}
    )
    assert result.exit_code == 0
    assert "SYREN_BLENDER_PORT" in result.stderr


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
    result = runner.invoke(app, ["config", "show"], env={"SYREN_BLENDER_PORT": "1234"})
    assert result.exit_code == 0
    lines = result.stdout.splitlines()
    assert lines[0] == f"# {config_file}"
    assert "blender_port = 1234" in lines
    assert "blender_host = localhost" in lines


def plain_render(out: Path, number: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (2, 2), (number, 0, 0)).save(out / f"{number:04d}.png")
    render = {"image": f"{number:04d}.png", "camera": {}}
    (out / f"{number:04d}.json").write_text(json.dumps(render))


def test_dataset_index_writes_the_list_and_reports_skipped_renders(tmp_path: Path) -> None:
    shop = tmp_path / "out" / "shop"
    plain_render(shop, 1)
    plain_render(shop, 2)
    (shop / "0002.png").unlink()
    result = runner.invoke(app, ["dataset", "index", "shop"])
    assert result.exit_code == 0
    assert result.stdout.strip() == str(shop / "index.json")
    assert "0002.json" in result.stderr


def test_dataset_export_names_the_folder_after_the_project_or_the_user(tmp_path: Path) -> None:
    shop = tmp_path / "out" / "shop"
    plain_render(shop, 1)
    result = runner.invoke(app, ["dataset", "export", "shop"])
    assert result.exit_code == 0
    assert str(shop / "shop_dataset") in result.stdout
    assert (shop / "shop_dataset" / "images" / "shop_dataset_img_1.png").is_file()
    runner.invoke(app, ["dataset", "export", "shop", "--name", "chairs"])
    assert (shop / "chairs" / "images" / "shop_chairs_img_1.png").is_file()


def test_dataset_export_uses_the_given_script_before_the_stored_one(tmp_path: Path) -> None:
    shop = tmp_path / "out" / "shop"
    plain_render(shop, 1)
    for name in ("stored", "given"):
        (tmp_path / f"{name}.py").write_text(f"def save(r, out):\n    (out / '{name}').touch()\n")
    runner.invoke(app, ["config", "set", "layout_script", str(tmp_path / "stored.py")])
    runner.invoke(app, ["dataset", "export", "shop", "--name", "a"])
    runner.invoke(
        app,
        ["dataset", "export", "shop", "--name", "b", "--script", str(tmp_path / "given.py")],
    )
    assert [p.name for p in (shop / "a").iterdir()] == ["stored"]
    assert [p.name for p in (shop / "b").iterdir()] == ["given"]


@pytest.mark.parametrize("command", ["index", "export"])
def test_dataset_commands_explain_a_project_without_renders(command: str) -> None:
    result = runner.invoke(app, ["dataset", command, "ghost"])
    assert result.exit_code == 1
    assert "no renders" in result.stderr
    assert "Traceback" not in result.stderr


def test_dataset_test_shows_the_render_the_files_and_unsaved_images(tmp_path: Path) -> None:
    path = tmp_path / "my_layout.py"
    path.write_text(
        "import shutil\n"
        "def save(render, out):\n"
        "    if render.labels:\n"
        "        shutil.copy(render.image, out / f'{render.name}.png')\n"
    )
    result = runner.invoke(app, ["dataset", "test", str(path)])
    assert result.exit_code == 0
    assert '"all_labels"' in result.stdout
    assert "sample_dataset_img_2.png" in result.stdout
    assert "sample_dataset_img_3" in result.stderr


def test_dataset_test_fails_with_the_line_of_the_mistake(tmp_path: Path) -> None:
    path = tmp_path / "my_layout.py"
    path.write_text("def save(render, out):\n    print(render.lables)\n")
    result = runner.invoke(app, ["dataset", "test", str(path)])
    assert result.exit_code == 1
    assert "line 2" in result.stderr
    assert "lables" in result.stderr


def test_dataset_layouts_lists_what_can_be_used() -> None:
    folder = custom_dir()
    folder.mkdir(parents=True)
    (folder / "mine.json").write_text('{"extends": "hf_flat", "description": "Ours"}')
    (folder / "broken.json").write_text("{")
    result = runner.invoke(app, ["dataset", "layouts"])
    assert result.exit_code == 0
    assert "mine (your own): Ours" in result.stdout
    assert "yolo_detect: YOLO object detection" in result.stdout
    assert "broken (your own) cannot be used: " in result.stdout


def test_dataset_export_takes_a_layout_by_name_or_from_the_settings(tmp_path: Path) -> None:
    shop = tmp_path / "out" / "shop"
    plain_render(shop, 1)
    runner.invoke(app, ["config", "set", "layout", "hf_flat"])
    runner.invoke(app, ["dataset", "export", "shop", "--name", "a"])
    args = ["dataset", "export", "shop", "--name", "b", "--layout", "yolo_detect"]
    assert runner.invoke(app, args).exit_code == 0
    assert (shop / "a" / "shop_a_img_1.png").is_file()
    assert (shop / "b" / "images" / "train" / "shop_b_img_1.jpg").is_file()


def test_dataset_export_takes_a_layout_or_a_script(tmp_path: Path) -> None:
    shop = tmp_path / "out" / "shop"
    plain_render(shop, 1)
    args = ["dataset", "export", "shop", "--layout", "hf_flat", "--script", "mine.py"]
    result = runner.invoke(app, args)
    assert result.exit_code == 1
    assert "not both" in result.stderr


def test_dataset_test_tries_a_layout_by_name_or_file(tmp_path: Path) -> None:
    path = tmp_path / "mine.json"
    path.write_text('{"extends": "yolo_detect", "name": "{#:05d}"}')
    named = runner.invoke(app, ["dataset", "test", "yolo_detect"])
    given = runner.invoke(app, ["dataset", "test", str(path)])
    assert (named.exit_code, given.exit_code) == (0, 0)
    assert "labels/val/sample_dataset_img_3.txt" in named.stdout
    assert "labels/val/00003.txt" in given.stdout
    assert "blender renders: image, object_mask" in given.stdout
    assert '"val": "images/val"' in given.stdout


@pytest.mark.parametrize(
    ("layout", "message"), [("coco", "available: hf_flat"), ("gone.json", "gone.json")]
)
def test_dataset_test_explains_a_layout_that_is_not_there(layout: str, message: str) -> None:
    result = runner.invoke(app, ["dataset", "test", layout])
    assert result.exit_code == 1
    assert message in result.stderr
