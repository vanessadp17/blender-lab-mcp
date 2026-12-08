import importlib.util
import os

import pytest

TIERS = ("unit", "bpy", "integration", "live")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    has_bpy = importlib.util.find_spec("bpy") is not None
    for item in items:
        tier = item.path.relative_to(config.rootpath).parts[1]
        if tier not in TIERS:
            continue
        item.add_marker(getattr(pytest.mark, tier))
        if tier == "bpy" and not has_bpy:
            if os.environ.get("BLAB_REQUIRE_BPY") == "1":
                raise pytest.UsageError("bpy is required but not installed")
            item.add_marker(pytest.mark.skip(reason="bpy not installed"))
