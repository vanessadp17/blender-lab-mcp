import importlib.util
import os
from pathlib import Path

import pytest

TIERS = ("unit", "bpy", "integration", "live")


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    in_bpy_tier = collection_path.is_relative_to(config.rootpath / "tests" / "bpy")
    if not in_bpy_tier or importlib.util.find_spec("bpy") is not None:
        return None
    if os.environ.get("BLAB_REQUIRE_BPY") == "1":
        return None
    return True


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    for item in items:
        tier = item.path.relative_to(config.rootpath).parts[1]
        if tier in TIERS:
            item.add_marker(getattr(pytest.mark, tier))
