from pathlib import Path

import pytest

from syren import __version__
from tests.mcp_helpers import PHONE_LENS, call, call_text, server_for, write_phone
from tests.unit.fake_blender import FakeBlender, Responder, called, ok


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


def test_create_camera_sends_the_focus_distance(tmp_path: Path) -> None:
    with FakeBlender(ok(camera_info())) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_camera", **CAMERA, focus_mm=1500)
    assert not failed
    assert "'focus_mm': 1500.0" in fake.requests[0]["code"]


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


def phone_readback(focal: float = 5.1, sensor: float = 6.79) -> dict[str, object]:
    return {
        **camera_info(offset=[0.0, 0.0], focal=focal),
        "sensor_width_mm": sensor,
        "resolution_px": [4032, 3024],
    }


PROFILE_CAMERA: dict[str, object] = {
    "name": "phone",
    "location_mm": [0, -4000, 1000],
    "target_name": "table",
    "profile": "phone_one",
}


def test_a_profile_fills_the_optics_and_the_aperture(tmp_path: Path) -> None:
    write_phone(tmp_path)
    with FakeBlender(ok(phone_readback())) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_camera", **PROFILE_CAMERA)
    assert not failed
    code = fake.requests[0]["code"]
    assert "'focal_length_mm': 5.1" in code
    assert "'sensor_width_mm': 6.79" in code
    assert "'resolution_px': (4032, 3024)" in code
    assert "'f_number': 1.6" in code
    assert "'profile': 'phone_one'" in code
    assert "'lens': 'main'" in code


def test_explicit_optics_override_the_profile(tmp_path: Path) -> None:
    write_phone(tmp_path)
    with FakeBlender(ok(phone_readback(focal=7.0))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "create_camera",
            **PROFILE_CAMERA,
            focal_length_mm=7,
            f_number=2.0,
        )
    assert not failed
    code = fake.requests[0]["code"]
    assert "'focal_length_mm': 7.0" in code
    assert "'sensor_width_mm': 6.79" in code
    assert "'f_number': 2.0" in code
    assert "'profile'" not in code
    assert "'lens'" not in code


def test_a_named_lens_of_a_profile_is_used(tmp_path: Path) -> None:
    write_phone(tmp_path, {"main": PHONE_LENS, "tele": {**PHONE_LENS, "f_number": 2.8}})
    with FakeBlender(ok(phone_readback())) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "create_camera", **PROFILE_CAMERA, lens="tele"
        )
    assert not failed
    assert "'f_number': 2.8" in fake.requests[0]["code"]
    assert "'lens': 'tele'" in fake.requests[0]["code"]


@pytest.mark.parametrize(
    "args",
    [{"profile": "ghost"}, {"lens": "ghost"}, {"profile": None}],
)
def test_a_bad_profile_or_missing_optics_is_rejected_before_calling_blender(
    args: dict[str, object], tmp_path: Path
) -> None:
    write_phone(tmp_path)
    with FakeBlender(ok(phone_readback())) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "create_camera", **{**PROFILE_CAMERA, **args}
        )
    assert failed
    assert fake.requests == []


def test_a_camera_without_a_profile_sends_no_aperture(tmp_path: Path) -> None:
    with FakeBlender(ok(camera_info())) as fake:
        call(server_for(fake.port, tmp_path), "create_camera", **CAMERA)
    code = fake.requests[0]["code"]
    assert "'f_number'" not in code
    assert "'profile'" not in code


FRAME: dict[str, object] = {
    "sensor_width_mm": 9.6,
    "resolution_px": [4000, 3000],
    "crop": None,
}


def edits(info: dict[str, object], frame: dict[str, object] | None = None) -> Responder:
    names = {"profile": "phone_one", "lens": "main"}
    known = {"focal_length_mm": 6.9, "frame": frame or FRAME, **names}
    cameras = ok({"problems": [], "cameras": {"phone": known}})
    return lambda request: (cameras if called(request)[0] == "check_cameras" else ok(info))(request)


def edited(**extra: object) -> dict[str, object]:
    return {**camera_info(offset=[20.0, 10.0]), "previous": {"was": "phone"}, **extra}


def test_edit_camera_sends_only_what_changes_and_keeps_the_change(tmp_path: Path) -> None:
    with FakeBlender(ok(edited(location_mm=[2000, -2000, 1000]))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "edit_camera",
            name="phone",
            location_mm=[2000, -2000, 1000],
        )
    assert not failed, data
    assert len(fake.requests) == 1
    code = fake.requests[0]["code"]
    assert "def pose_camera" in code
    assert "'name': 'phone'" in code
    assert "'location_mm': (2000.0, -2000.0, 1000.0)" in code
    assert "'focal_length_mm'" not in code
    assert code.endswith(f"\nmark_scene({__version__!r})\n")
    assert data["target_fully_in_frame"] is True
    assert "previous" not in data


def test_edit_camera_resolves_a_profile_into_optics(tmp_path: Path) -> None:
    write_phone(tmp_path)
    with FakeBlender(edits(edited(**phone_readback()))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path), "edit_camera", name="phone", profile="phone_one"
        )
    assert not failed, data
    code = fake.requests[-1]["code"]
    assert "'focal_length_mm': 5.1" in code
    assert "'resolution_px': (4032, 3024)" in code
    assert "'lens': 'main'" in code


def test_edit_camera_fails_when_blender_reports_another_place(tmp_path: Path) -> None:
    with FakeBlender(ok(edited(location_mm=[0, 0, 0]))) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "edit_camera",
            name="phone",
            location_mm=[2000, -2000, 1000],
        )
    assert failed
    assert "location_mm" in text


@pytest.mark.parametrize(
    ("field", "asked"),
    [
        ("focal_length_mm", 12),
        ("sensor_width_mm", 4.8),
        ("resolution_px", [64, 48]),
        ("frame_offset_pct", [-30, 0]),
    ],
)
def test_edit_camera_fails_when_blender_reports_other_optics_or_framing(
    tmp_path: Path, field: str, asked: object
) -> None:
    with FakeBlender(edits(edited())) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path), "edit_camera", name="phone", **{field: asked}
        )
    assert failed
    assert f"reports {field}" in text


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"rotation_deg": [80, 0, 10], "target_name": "table"},
        {"target_name": "table", "look_at_mm": [0, 0, 0]},
        {"lens": "main"},
        {"profile": "missing"},
    ],
)
def test_edit_camera_rejects_bad_arguments_before_calling_blender(
    tmp_path: Path, arguments: dict[str, object]
) -> None:
    with FakeBlender(ok(edited())) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "edit_camera", name="phone", **arguments)
    assert failed
    assert fake.requests == []


def test_instructions_mention_edit_camera(tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    assert server.instructions is not None
    assert "edit_camera" in server.instructions


def test_create_camera_sends_its_parent(tmp_path: Path) -> None:
    with FakeBlender(ok(camera_info())) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "create_camera", **CAMERA, parent_name="rig"
        )
    assert not failed
    assert "'parent_name': 'rig'" in fake.requests[0]["code"]


def test_create_camera_without_a_parent_sends_none(tmp_path: Path) -> None:
    with FakeBlender(ok(camera_info())) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "create_camera", **CAMERA)
    assert not failed
    assert "'parent_name'" not in fake.requests[0]["code"]


@pytest.mark.parametrize("parent_name", ["rig", ""])
def test_edit_camera_sends_a_parent_or_an_empty_one_to_remove_it(
    tmp_path: Path, parent_name: str
) -> None:
    with FakeBlender(ok(edited(parent_name=parent_name or None))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path), "edit_camera", name="phone", parent_name=parent_name
        )
    assert not failed, data
    assert f"'parent_name': {parent_name!r}" in fake.requests[0]["code"]


def test_create_camera_crops_before_it_aims(tmp_path: Path) -> None:
    info = {**camera_info(), "resolution_px": [4000, 2250]}
    with FakeBlender(ok(info)) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "create_camera",
            **CAMERA,
            crop={"aspect_ratio": [16, 9]},
        )
    assert not failed, data
    _, asked = called(fake.requests[0])
    assert asked["resolution_px"] == (4000, 2250)
    assert asked["frame_offset_pct"] == (70, 50)
    assert asked["frame"] == {**FRAME, "crop": {"aspect_ratio": [16, 9]}}
    assert "crop" not in asked


@pytest.mark.parametrize("tool", ["create_camera", "edit_camera"])
def test_a_crop_is_given_in_one_way(tmp_path: Path, tool: str) -> None:
    camera = CAMERA if tool == "create_camera" else {"name": "phone"}
    with FakeBlender(edits(edited())) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            tool,
            **camera,
            crop={"aspect_ratio": 1, "size_px": [10, 10]},
        )
    assert failed
    assert "aspect_ratio or size_px, not both" in text
    assert fake.requests == []


def test_edit_camera_crops_from_the_full_frame_and_keeps_the_lens(tmp_path: Path) -> None:
    wide = {**FRAME, "crop": {"aspect_ratio": [16, 9]}}
    info = edited(sensor_width_mm=7.2, resolution_px=[3000, 3000])
    with FakeBlender(edits(info, wide)) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path), "edit_camera", name="phone", crop={"aspect_ratio": 1}
        )
    assert not failed, data
    _, asked = called(fake.requests[1])
    assert asked["resolution_px"] == (3000, 3000)
    assert asked["sensor_width_mm"] == pytest.approx(7.2)
    assert (asked["profile"], asked["lens"]) == ("phone_one", "main")


def test_edit_camera_refuses_a_crop_that_does_not_fit_before_it_changes_anything(
    tmp_path: Path,
) -> None:
    with FakeBlender(edits(edited())) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "edit_camera",
            name="phone",
            crop={"size_px": [5000, 100]},
        )
    assert failed
    assert "larger than the 'main' image, 4000 x 3000" in text
    assert len(fake.requests) == 1


def test_edit_camera_reports_a_camera_that_cannot_be_cropped(tmp_path: Path) -> None:
    missing = ok({"problems": ["camera 'phone' does not exist"], "cameras": {}})
    with FakeBlender(missing) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path), "edit_camera", name="phone", crop="none"
        )
    assert failed
    assert "camera 'phone' does not exist" in text


def test_a_new_camera_may_say_that_it_has_no_crop(tmp_path: Path) -> None:
    with FakeBlender(ok(camera_info())) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "create_camera", **CAMERA, crop="none")
    assert not failed, data
    assert called(fake.requests[0])[1]["resolution_px"] == (4000, 3000)
