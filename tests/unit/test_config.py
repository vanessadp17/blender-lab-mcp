import json
import sys
from pathlib import Path

import pytest
from platformdirs import user_documents_path

from syren.config import Settings, config_path, read_config, write_config


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "SYREN_ASSETS_DIR",
        "SYREN_OUT_DIR",
        "SYREN_BLENDER_HOST",
        "SYREN_BLENDER_PORT",
        "SYREN_RENDER_TIMEOUT",
        "SYREN_PROFILES_DIR",
        "SYREN_PROJECTS_DIR",
        "SYREN_LAYOUT_SCRIPT",
    ):
        monkeypatch.delenv(key, raising=False)


def test_defaults_match_the_lab_addon() -> None:
    settings = Settings()
    assert settings.blender_host == "localhost"
    assert settings.blender_port == 9876


def test_renders_get_a_longer_timeout_than_other_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Settings().render_timeout > Settings().blender_timeout
    monkeypatch.setenv("SYREN_RENDER_TIMEOUT", "5")
    assert Settings().render_timeout == 5


def test_the_users_assets_are_beside_the_config_file(config_file: Path) -> None:
    settings = Settings()
    assert settings.assets_dir == config_file.parent / "assets"
    assert settings.profiles_dir == config_file.parent / "assets" / "camera_profiles"


def test_env_overrides(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SYREN_BLENDER_PORT", "1234")
    monkeypatch.setenv("SYREN_OUT_DIR", str(tmp_path / "renders"))
    settings = Settings()
    assert settings.blender_port == 1234
    assert settings.out_dir == tmp_path / "renders"


def test_profiles_follow_a_moved_assets_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SYREN_ASSETS_DIR", str(tmp_path / "inputs"))
    assert Settings().profiles_dir == tmp_path / "inputs" / "camera_profiles"
    monkeypatch.setenv("SYREN_PROFILES_DIR", str(tmp_path / "phones"))
    assert Settings().profiles_dir == tmp_path / "phones"


def test_the_config_file_is_in_the_users_config_folder() -> None:
    path = config_path()
    assert path.is_absolute()
    assert path.parts[-2:] == ("syren", "config.json")
    assert not path.is_relative_to(sys.prefix)


def test_the_config_file_overrides_defaults(config_file: Path) -> None:
    write_config({"blender_port": 4321})
    assert config_file.is_file()
    assert Settings().blender_port == 4321


def test_environment_and_arguments_override_the_config_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_config({"blender_port": 4321})
    monkeypatch.setenv("SYREN_BLENDER_PORT", "1234")
    assert Settings().blender_port == 1234
    assert Settings(blender_port=99).blender_port == 99


def test_a_missing_config_file_is_empty() -> None:
    assert read_config() == {}


@pytest.mark.parametrize("text", ["{broken", "[]"])
def test_an_unreadable_config_file_is_named_in_the_error(config_file: Path, text: str) -> None:
    config_file.parent.mkdir()
    config_file.write_text(text)
    with pytest.raises(ValueError, match=r"config\.json"):
        Settings()


def test_the_config_file_keeps_non_ascii_paths(config_file: Path) -> None:
    write_config({"out_dir": "/sc\U000000e8nes"})
    assert json.loads(config_file.read_text(encoding="utf-8")) == {"out_dir": "/sc\U000000e8nes"}
    assert Settings().out_dir == Path("/sc\U000000e8nes").absolute()


def test_folders_are_expanded_and_absolute(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    settings = Settings(out_dir=Path("renders"), assets_dir=Path("~/inputs"))
    assert settings.out_dir == tmp_path / "renders"
    assert settings.assets_dir == Path.home() / "inputs"


def test_projects_default_to_the_documents_folder(tmp_path: Path) -> None:
    assert Settings().projects_dir == user_documents_path() / "Syren"
    assert Settings(projects_dir=tmp_path).projects_dir == tmp_path


def test_output_defaults_to_the_folder_of_the_config_file(
    monkeypatch: pytest.MonkeyPatch, config_file: Path, tmp_path: Path
) -> None:
    assert Settings().out_dir == config_file.parent / "out"
    write_config({"out_dir": str(tmp_path / "renders")})
    assert Settings().out_dir == tmp_path / "renders"
