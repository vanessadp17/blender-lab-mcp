import asyncio
from pathlib import Path

import pytest

from syren import __version__
from tests.mcp_helpers import call, call_text, server_for
from tests.unit.fake_blender import FakeBlender, error, ok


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
        failed, data = call(
            server_for(fake.port, tmp_path), "execute_blender_code", code="x", changes_scene=False
        )
    assert not failed
    assert data["result"] == {"n": 3}
    assert data["stdout"] == "printed"
    assert fake.requests[0]["strict_json"] is False
    assert fake.requests[0]["code"] == "x"


def test_execute_blender_code_surfaces_blender_errors(tmp_path: Path) -> None:
    with FakeBlender(error("Traceback: boom")) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "execute_blender_code", code="x", changes_scene=True
        )
    assert failed


def test_execute_blender_code_must_say_whether_it_changes_the_scene(tmp_path: Path) -> None:
    with FakeBlender(ok({})) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "execute_blender_code", code="x")
    assert failed
    assert fake.requests == []


def test_the_server_introduces_itself_as_syren(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.name == "syren"
    assert (server.instructions or "").startswith("Syren builds")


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
        "render_shots",
        "orbit_shots",
        "list_objects",
        "get_object",
        "list_cameras",
        "move_object",
        "rotate_object",
        "delete_object",
        "clear_scene",
        "set_material",
        "add_light",
        "import_model",
    ],
)
def test_tools_are_described(tool: str, tmp_path: Path) -> None:
    async def run() -> str:
        tools = await server_for(1, tmp_path).list_tools()
        return next(t.description or "" for t in tools if t.name == tool)

    assert asyncio.run(run())


OPTICS = {"focal_length_mm": 50}
AIM = {"look_at_mm": [0, 0, 0]}
ORBIT = {"camera_name": "cam", "distance_mm": 1, "height_mm": 1, "count": 1, "aim": AIM}


@pytest.mark.parametrize(
    ("tool", "arguments", "unknown"),
    [
        ("create_camera", {"name": "cam", "optics": OPTICS, "aim": AIM, "lens": "tele"}, "lens"),
        ("edit_camera", {"name": "cam", "location_mm": [0, 0, 0], **OPTICS}, "focal_length_mm"),
        ("edit_camera", {"name": "cam", "optics": OPTICS, "target_name": "box"}, "target_name"),
        ("orbit_shots", {**ORBIT, "profile": "pixel", "lens": "tele"}, "lens, profile"),
        ("orbit_shots", {**ORBIT, "frame_offset_pct": [10, 0]}, "frame_offset_pct"),
        ("move_object", {"name": "box", "location_mm": [0, 0, 0], "locaton": 1}, "locaton"),
    ],
)
def test_an_argument_that_a_tool_does_not_have_is_refused(
    tmp_path: Path, tool: str, arguments: dict[str, object], unknown: str
) -> None:
    with FakeBlender(ok({})) as fake:
        failed, text = call_text(server_for(fake.port, tmp_path), tool, **arguments)
    assert failed
    assert text.startswith(f"{tool} does not take {unknown}; it takes ")
    assert fake.requests == []


def test_the_refusal_names_the_arguments_that_replace_the_old_ones(tmp_path: Path) -> None:
    _, text = call_text(server_for(1, tmp_path), "edit_camera", name="cam", focal_length_mm=50)
    assert "it takes name, location_mm, aim, optics, portrait" in text


@pytest.mark.parametrize(
    ("tool", "arguments", "hint"),
    [
        ("edit_camera", {"name": "cam", "focal_length_mm": 50}, 'optics={"focal_length_mm": 50}'),
        (
            "orbit_shots",
            {**ORBIT, "frame_offset_pct": [10, 0], "profile": "pixel", "lens": "tele"},
            'optics={"lens": "tele", "profile": "pixel"} and aim={"frame_offset_pct": [10, 0]}',
        ),
    ],
)
def test_the_refusal_shows_where_an_old_camera_argument_goes(
    tmp_path: Path, tool: str, arguments: dict[str, object], hint: str
) -> None:
    _, text = call_text(server_for(1, tmp_path), tool, **arguments)
    assert text.endswith(f"; give {hint} instead")


def test_the_refusal_gives_no_camera_hint_for_another_tool(tmp_path: Path) -> None:
    _, text = call_text(server_for(1, tmp_path), "ping", lens="tele")
    assert text == "ping does not take lens; it takes no arguments"


def test_an_unknown_tool_is_still_named_in_the_error(tmp_path: Path) -> None:
    failed, text = call_text(server_for(1, tmp_path), "nope", name="cam")
    assert failed
    assert "nope" in text
