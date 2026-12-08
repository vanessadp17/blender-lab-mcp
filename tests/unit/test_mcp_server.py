import asyncio
import time
from pathlib import Path

import pytest
from mcp.server.fastmcp import FastMCP

from blender_lab import __version__
from blender_lab.bridge.client import BlenderClient
from blender_lab.config import Settings
from blender_lab.mcp_server import create_server
from tests.mcp_helpers import call
from tests.unit.fake_blender import FakeBlender, error, ok


def server_for(port: int, tmp_path: Path) -> FastMCP:
    settings = Settings(root=tmp_path)
    return create_server(settings, BlenderClient("127.0.0.1", port, 1.0))


def test_ping_reports_version_and_paths(tmp_path: Path) -> None:
    failed, data = call(server_for(1, tmp_path), "ping")
    assert not failed
    assert data["version"] == __version__
    assert data["assets_dir"] == str(tmp_path / "assets")
    assert data["out_dir"] == str(tmp_path / "out")


def test_blender_status_connected(tmp_path: Path) -> None:
    probe = {"blender_version": "5.3.0", "unit_system": "METRIC"}
    with FakeBlender(ok(probe)) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "blender_status")
    assert not failed
    assert data["connected"] is True
    assert data["blender_version"] == "5.3.0"
    assert "def probe" in fake.requests[0]["code"]


def test_blender_status_unreachable_explains_how_to_fix(tmp_path: Path) -> None:
    failed, data = call(server_for(1, tmp_path), "blender_status")
    assert not failed
    assert data["connected"] is False
    assert "add-on" in data["hint"]


def test_execute_blender_code_returns_result_and_output(tmp_path: Path) -> None:
    with FakeBlender(ok({"n": 3}, stdout="printed")) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "execute_blender_code", code="x")
    assert not failed
    assert data["result"] == {"n": 3}
    assert data["stdout"] == "printed"
    assert fake.requests[0]["strict_json"] is False


def test_execute_blender_code_surfaces_blender_errors(tmp_path: Path) -> None:
    with FakeBlender(error("Traceback: boom")) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "execute_blender_code", code="x")
    assert failed


def test_instructions_point_at_real_tools(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "blender_status" in server.instructions


@pytest.mark.parametrize(
    "tool",
    [
        "ping",
        "blender_status",
        "execute_blender_code",
        "create_object",
        "create_camera",
        "render_camera",
    ],
)
def test_tools_are_described(tool: str, tmp_path: Path) -> None:
    async def run() -> str:
        tools = await server_for(1, tmp_path).list_tools()
        return next(t.description or "" for t in tools if t.name == tool)

    assert asyncio.run(run())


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


def camera_info(offset: list[float] | None = None, focal: float = 6.9) -> dict[str, object]:
    return {
        "name": "phone",
        "location_mm": [0, -4000, 1000],
        "focal_length_mm": focal,
        "sensor_width_mm": 9.6,
        "sensor_height_mm": 7.2,
        "resolution_px": [4000, 3000],
        "fov_deg": [70.0, 55.0],
        "target_mm": [0, 0, 370],
        "frame_offset_pct": offset or [70.0, 50.0],
        "target_bounds_pct": [[40.0, 20.0], [90.0, 70.0]],
        "target_fully_in_frame": True,
    }


CAMERA: dict[str, object] = {
    "name": "phone",
    "location_mm": [0, -4000, 1000],
    "focal_length_mm": 6.9,
    "sensor_width_mm": 9.6,
    "resolution_px": [4000, 3000],
    "target_name": "table",
    "frame_offset_pct": [70, 50],
}


def test_create_camera_sends_millimetres_and_returns_the_readback(tmp_path: Path) -> None:
    with FakeBlender(ok(camera_info())) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "create_camera", **CAMERA)
    assert not failed
    assert data["target_fully_in_frame"] is True
    code = fake.requests[0]["code"]
    assert "def create_camera" in code
    assert "'focal_length_mm': 6.9" in code
    assert "'target_name': 'table'" in code
    assert "'frame_offset_pct': (70.0, 50.0)" in code
    assert "'look_at_mm'" not in code


def test_create_camera_can_look_at_a_point(tmp_path: Path) -> None:
    args = {k: v for k, v in CAMERA.items() if k != "target_name"}
    with FakeBlender(ok(camera_info())) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "create_camera", look_at_mm=[0, 0, 370], **args
        )
    assert not failed
    assert "'look_at_mm': (0.0, 0.0, 370.0)" in fake.requests[0]["code"]
    assert "'target_name'" not in fake.requests[0]["code"]


def test_create_camera_fails_when_blender_reports_other_optics(tmp_path: Path) -> None:
    with FakeBlender(ok(camera_info(focal=69.0))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_camera", **CAMERA)
    assert failed


def test_create_camera_fails_when_the_target_lands_elsewhere(tmp_path: Path) -> None:
    with FakeBlender(ok(camera_info(offset=[0.0, 0.0]))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_camera", **CAMERA)
    assert failed


@pytest.mark.parametrize(
    "args",
    [
        {"target_name": None},
        {"look_at_mm": [0, 0, 370]},
        {"frame_offset_pct": [100, 0]},
        {"frame_offset_pct": [0, -100]},
        {"frame_offset_pct": [0]},
        {"focal_length_mm": 0},
        {"sensor_width_mm": -9.6},
        {"resolution_px": [0, 3000]},
        {"resolution_px": [4000]},
    ],
)
def test_create_camera_rejects_bad_arguments_before_calling_blender(
    args: dict[str, object], tmp_path: Path
) -> None:
    with FakeBlender(ok(camera_info())) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_camera", **{**CAMERA, **args})
    assert failed
    assert fake.requests == []


def test_instructions_mention_create_camera(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "create_camera" in server.instructions


def render_info(tmp_path: Path, name: str = "0001.png") -> dict[str, object]:
    image = tmp_path / "out" / "untitled" / name
    image.parent.mkdir(parents=True, exist_ok=True)
    image.write_bytes(b"image")
    return {
        "image_path": str(image),
        "metadata_path": str(image.with_suffix(".json")),
        "number": 1,
        "project": "untitled",
        "format": "PNG",
        "engine": "CYCLES",
        "resolution_px": [4000, 3000],
    }


def test_render_camera_sends_the_format_engine_and_output_folder(tmp_path: Path) -> None:
    with FakeBlender(ok(render_info(tmp_path, "0001.jpg"))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "render_camera",
            format="jpeg",
            quality=90,
            engine="workbench",
            samples=8,
        )
    assert not failed
    assert data["number"] == 1
    code = fake.requests[0]["code"]
    assert "def render_image" in code
    assert f"'out_dir': {str(tmp_path / 'out')!r}" in code
    assert "'file_format': 'JPEG'" in code
    assert "'extension': '.jpg'" in code
    assert "'settings': {'quality': 90}" in code
    assert "'engine': 'BLENDER_WORKBENCH'" in code
    assert "'samples': 8" in code
    assert "'device': 'CPU'" in code
    assert "'camera_name'" not in code


def test_render_camera_defaults_to_a_cpu_cycles_png(tmp_path: Path) -> None:
    with FakeBlender(ok(render_info(tmp_path))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera")
    assert not failed
    code = fake.requests[0]["code"]
    assert "'file_format': 'PNG'" in code
    assert "'engine': 'CYCLES'" in code
    assert "'device': 'CPU'" in code
    assert "'settings': {}" in code


def test_render_camera_sends_the_camera_name_and_gpu_choice(tmp_path: Path) -> None:
    with FakeBlender(ok(render_info(tmp_path))) as fake:
        call(server_for(fake.port, tmp_path), "render_camera", camera_name="phone", device="gpu")
    code = fake.requests[0]["code"]
    assert "'camera_name': 'phone'" in code
    assert "'device': 'GPU'" in code


def test_render_camera_waits_longer_than_the_normal_timeout(tmp_path: Path) -> None:
    def slow(request: dict[str, object]) -> list[bytes]:
        time.sleep(0.6)
        return ok(render_info(tmp_path))(request)

    settings = Settings(root=tmp_path, render_timeout=5)
    with FakeBlender(slow) as fake:
        server = create_server(settings, BlenderClient("127.0.0.1", fake.port, 0.2))
        failed, _ = call(server, "render_camera")
    assert not failed


@pytest.mark.parametrize(
    "args",
    [
        {"format": "png", "quality": 90},
        {"format": "jpeg", "quality": 0},
        {"format": "jpeg", "quality": 101},
        {"format": "gif"},
        {"engine": "luxcore"},
        {"device": "tpu"},
        {"samples": 0},
    ],
)
def test_render_camera_rejects_bad_arguments_before_calling_blender(
    args: dict[str, object], tmp_path: Path
) -> None:
    with FakeBlender(ok(render_info(tmp_path))) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera", **args)
    assert failed
    assert fake.requests == []


def test_render_camera_fails_when_the_image_is_not_on_disk(tmp_path: Path) -> None:
    info = render_info(tmp_path)
    Path(str(info["image_path"])).unlink()
    with FakeBlender(ok(info)) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "render_camera")
    assert failed


def test_instructions_mention_render_camera(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "render_camera" in server.instructions
