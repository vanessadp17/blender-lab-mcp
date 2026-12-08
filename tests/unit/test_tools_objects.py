from pathlib import Path

import pytest

from tests.mcp_helpers import call, server_for
from tests.unit.fake_blender import FakeBlender, ok

TABLE_MM: list[float] = [1200, 750, 740]


def created(size: list[float], name: str = "table") -> dict[str, object]:
    return {"name": name, "dimensions_mm": size, "location_mm": [0, 0, 0]}


def test_create_object_sends_millimetres_and_returns_the_readback(tmp_path: Path) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path), "create_object", name="table", size_mm=TABLE_MM
        )
    assert not failed
    assert data["dimensions_mm"] == TABLE_MM
    assert "def create_box" in fake.requests[0]["code"]
    assert "'size_mm': (1200.0, 750.0, 740.0)" in fake.requests[0]["code"]


def test_create_object_fails_when_blender_reports_the_wrong_scale(tmp_path: Path) -> None:
    with FakeBlender(ok(created([12000.0, 7500.0, 7400.0]))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "create_object", name="table", size_mm=TABLE_MM
        )
    assert failed


@pytest.mark.parametrize("size", [[0, 750, 740], [-1200, 750, 740], [1200, 750], [1e999, 1, 1]])
def test_create_object_rejects_bad_sizes_before_calling_blender(
    size: list[float], tmp_path: Path
) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_object", name="t", size_mm=size)
    assert failed
    assert fake.requests == []


def test_create_cylinder_sends_diameter_and_height_in_millimetres(tmp_path: Path) -> None:
    with FakeBlender(ok(created([80.0, 80.0, 300.0], "pipe"))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="pipe",
            shape="cylinder",
            diameter_mm=80,
            height_mm=300,
        )
    assert not failed
    assert data["dimensions_mm"] == [80.0, 80.0, 300.0]
    assert "def create_cylinder" in fake.requests[0]["code"]
    assert "'diameter_mm': 80.0" in fake.requests[0]["code"]


def test_create_cylinder_fails_when_blender_reports_the_wrong_scale(tmp_path: Path) -> None:
    with FakeBlender(ok(created([800.0, 800.0, 3000.0], "pipe"))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="pipe",
            shape="cylinder",
            diameter_mm=80,
            height_mm=300,
        )
    assert failed


@pytest.mark.parametrize(
    "args",
    [
        {"shape": "cylinder", "height_mm": 300},
        {"shape": "cylinder", "diameter_mm": 80},
        {"shape": "cylinder", "diameter_mm": 0, "height_mm": 300},
        {"shape": "cylinder", "diameter_mm": 80, "height_mm": 300, "size_mm": TABLE_MM},
        {"shape": "cylinder", "size_mm": TABLE_MM},
        {"shape": "box", "size_mm": TABLE_MM, "diameter_mm": 80},
        {"shape": "box"},
    ],
)
def test_create_object_rejects_arguments_that_do_not_match_the_shape(
    args: dict[str, object], tmp_path: Path
) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_object", name="t", **args)
    assert failed
    assert fake.requests == []


def test_create_object_sends_the_parent_name(tmp_path: Path) -> None:
    with FakeBlender(ok(created([50.0, 50.0, 700.0], "leg"))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="leg",
            size_mm=[50, 50, 700],
            parent_name="top",
        )
    assert not failed
    assert "'parent_name': 'top'" in fake.requests[0]["code"]


def test_create_object_does_not_send_a_parent_when_none_is_given(tmp_path: Path) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        call(server_for(fake.port, tmp_path), "create_object", name="t", size_mm=TABLE_MM)
    assert "'parent_name'" not in fake.requests[0]["code"]


def test_create_object_sends_the_label(tmp_path: Path) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "create_object",
            name="t",
            size_mm=TABLE_MM,
            label="table",
        )
    assert not failed
    assert "'label': 'table'" in fake.requests[0]["code"]


def test_create_object_rejects_an_empty_label_before_calling_blender(tmp_path: Path) -> None:
    with FakeBlender(ok(created(TABLE_MM))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "create_object", name="t", size_mm=TABLE_MM, label=""
        )
    assert failed
    assert fake.requests == []


def test_instructions_mention_create_object(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "create_object" in server.instructions
