import importlib.util
import os
from pathlib import Path

import pytest

from blender_lab import config, profiles

TIERS = ("unit", "bpy", "integration", "live")


@pytest.fixture(autouse=True)
def config_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "user_config" / "config.json"
    monkeypatch.setattr(config, "config_path", lambda: path)
    monkeypatch.setenv("BLAB_PROJECTS_DIR", str(tmp_path / "projects"))
    monkeypatch.setenv("BLAB_OUT_DIR", str(tmp_path / "out"))
    return path


@pytest.fixture(autouse=True)
def builtin_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "builtin_profiles"
    monkeypatch.setattr(profiles, "BUILTIN_DIR", path)
    return path


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    in_bpy_tier = collection_path.is_relative_to(config.rootpath / "tests" / "bpy")
    if not in_bpy_tier or importlib.util.find_spec("bpy") is not None:
        return None
    if os.environ.get("BLAB_REQUIRE_BPY") == "1":
        return None
    return True


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    skip_gpu = pytest.mark.skip(reason="gpu tests are skipped when CI is set")
    for item in items:
        tier = item.path.relative_to(config.rootpath).parts[1]
        if tier in TIERS:
            item.add_marker(getattr(pytest.mark, tier))
        if os.environ.get("CI") and "gpu" in item.keywords:
            item.add_marker(skip_gpu)
