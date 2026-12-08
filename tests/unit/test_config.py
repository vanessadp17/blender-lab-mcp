from pathlib import Path

import pytest

from blender_lab.config import Settings


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "BLAB_ROOT",
        "BLAB_ASSETS_DIR",
        "BLAB_OUT_DIR",
        "BLAB_BLENDER_HOST",
        "BLAB_BLENDER_PORT",
        "BLAB_RENDER_TIMEOUT",
        "BLAB_PROFILES_DIR",
    ):
        monkeypatch.delenv(key, raising=False)


def test_defaults_match_the_lab_addon() -> None:
    settings = Settings()
    assert settings.blender_host == "localhost"
    assert settings.blender_port == 9876


def test_renders_get_a_longer_timeout_than_other_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Settings().render_timeout > Settings().blender_timeout
    monkeypatch.setenv("BLAB_RENDER_TIMEOUT", "5")
    assert Settings().render_timeout == 5


def test_dirs_default_under_root(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("BLAB_ROOT", str(tmp_path))
    settings = Settings()
    assert settings.assets_dir == tmp_path / "assets"
    assert settings.out_dir == tmp_path / "out"
    assert settings.profiles_dir == tmp_path / "assets" / "profiles"


def test_env_overrides(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("BLAB_BLENDER_PORT", "1234")
    monkeypatch.setenv("BLAB_OUT_DIR", str(tmp_path / "renders"))
    settings = Settings()
    assert settings.blender_port == 1234
    assert settings.out_dir == tmp_path / "renders"


def test_profiles_follow_a_moved_assets_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("BLAB_ASSETS_DIR", str(tmp_path / "inputs"))
    assert Settings().profiles_dir == tmp_path / "inputs" / "profiles"
