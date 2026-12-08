import sys
import types
from typing import Any

import pytest

from blender_lab.bridge.snippets import build_call


@pytest.fixture
def stub_bpy(monkeypatch: pytest.MonkeyPatch) -> None:
    scene = types.SimpleNamespace(
        unit_settings=types.SimpleNamespace(system="METRIC", scale_length=1.0, length_unit="METERS")
    )
    bpy = types.SimpleNamespace(
        app=types.SimpleNamespace(version_string="5.3.0"),
        context=types.SimpleNamespace(scene=scene),
    )
    monkeypatch.setitem(sys.modules, "bpy", bpy)


def test_build_call_is_self_contained_source(stub_bpy: None) -> None:
    code = build_call("blender_lab.blender_side.probe", "probe")
    namespace: dict[str, Any] = {"result": {}}
    exec(code, namespace)
    assert namespace["result"]["blender_version"] == "5.3.0"


def test_build_call_passes_keyword_arguments() -> None:
    code = build_call("blender_lab.blender_side.probe", "probe", verbose=True)
    assert code.rstrip().endswith("result = probe(**{'verbose': True})")


def test_build_call_does_not_import_the_module() -> None:
    sys.modules.pop("blender_lab.blender_side.probe", None)
    build_call("blender_lab.blender_side.probe", "probe")
    assert "blender_lab.blender_side.probe" not in sys.modules
