import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from syren import __version__
from tests.mcp_helpers import PHONE_LENS, ZOOM_LENS, call, call_text, server_for, write_phone
from tests.unit.fake_blender import FakeBlender, called, error, ok, renders_a_chair

MARKED = f"\nmark_scene({__version__!r})\n"
SHOP = {"name": "shop", "path": "shop.blend", "object_count": 1}
OTHER = {"name": "other", "path": "other.blend", "object_count": 1}
Answer = Callable[[str, dict[str, Any]], dict[str, Any] | None]


def posed(asked: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": asked["name"],
        "location_mm": list(asked.get("location_mm", (0, 0, 0))),
        "focal_length_mm": asked.get("focal_length_mm", 6.9),
        "sensor_width_mm": asked.get("sensor_width_mm", 9.6),
        "resolution_px": list(asked.get("resolution_px", (2, 1))),
        "target_mm": None,
        "frame_offset_pct": list(asked.get("frame_offset_pct", (0, 0))),
        "target_fully_in_frame": None,
        "previous": {"was": asked["name"]},
    }


def plain_render(request: dict[str, Any]) -> list[bytes]:
    asked = called(request)[1]
    folder = Path(asked["out_dir"]) / "shop"
    folder.mkdir(parents=True, exist_ok=True)
    number = len(list(folder.glob("*.png"))) + 1
    image = folder / f"{number:04d}.png"
    image.write_bytes(b"image")
    image.with_suffix(".json").write_text(json.dumps({"image": image.name}))
    info = {
        "image_path": str(image),
        "metadata_path": str(image.with_suffix(".json")),
        "object_mask_path": None,
        "number": number,
        "project": "shop",
        "format": "PNG",
        "engine": "CYCLES",
        "resolution_px": [2, 1],
    }
    return ok(info)(request)


class Shop:
    def __init__(self, answer: Answer | None = None, dataset: bool = False) -> None:
        self.answer = answer or (lambda _function, _asked: None)
        self.dataset = dataset
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, request: dict[str, Any]) -> list[bytes]:
        function, asked = called(request)
        self.calls.append((function, asked))
        special = self.answer(function, asked)
        if special is not None:
            return ok(special)(request)
        if function == "check_cameras":
            frame = {"sensor_width_mm": 9.6, "resolution_px": [400, 300]}
            names = {"profile": "pixel", "lens": "main"}
            known = {"focal_length_mm": 6.9, "frame": frame, **names}
            cameras = dict.fromkeys(asked["cameras"], known)
            return ok({"problems": [], "cameras": cameras})(request)
        if function == "current_project":
            return ok(SHOP)(request)
        if function == "pose_camera":
            return ok(posed(asked))(request)
        if function == "restore_camera":
            return ok({"name": asked["name"]})(request)
        return renders_a_chair(request) if self.dataset else plain_render(request)

    def functions(self) -> list[str]:
        return [function for function, _ in self.calls]


def shots(*cameras: str, **fields: Any) -> list[dict[str, Any]]:
    return [{"camera_name": camera, **fields} for camera in cameras]


def test_each_shot_poses_its_camera_then_renders_through_it(tmp_path: Path) -> None:
    shop = Shop()
    with FakeBlender(shop) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[
                {"camera_name": "phone", "location_mm": [0, -2000, 1500]},
                {"camera_name": "phone", "aim": {"rotation_deg": [90, 0, 45]}},
            ],
        )
    assert not failed, data
    assert shop.functions() == [
        "check_cameras",
        "current_project",
        "current_project",
        "pose_camera",
        "render_image",
        "current_project",
        "pose_camera",
        "render_image",
        "current_project",
        "restore_camera",
    ]
    assert [shot["render"]["number"] for shot in data["shots"]] == [1, 2]
    assert data["shots"][0]["camera"]["location_mm"] == [0, -2000, 1500]
    assert "previous" not in data["shots"][0]["camera"]
    renders = [asked for function, asked in shop.calls if function == "render_image"]
    assert {asked["camera_name"] for asked in renders} == {"phone"}


def test_a_shot_sends_only_what_it_changes(tmp_path: Path) -> None:
    shop = Shop()
    with FakeBlender(shop) as fake:
        call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=shots("phone", f_number=2.8, focus_mm=900),
        )
    pose = next(asked for function, asked in shop.calls if function == "pose_camera")
    assert pose == {"name": "phone", "f_number": 2.8, "focus_mm": 900}


def test_posing_and_restoring_mark_the_scene_and_rendering_does_not(tmp_path: Path) -> None:
    with FakeBlender(Shop()) as fake:
        call(server_for(fake.port, tmp_path), "render_shots", shots=shots("phone"))
    codes = {called(request)[0]: request["code"] for request in fake.requests}
    assert codes["pose_camera"].endswith(MARKED)
    assert codes["restore_camera"].endswith(MARKED)
    assert "mark_scene" not in codes["render_image"]
    assert "mark_scene" not in codes["check_cameras"]


def test_each_camera_is_restored_once_to_its_state_before_the_list(tmp_path: Path) -> None:
    count = {"phone": 0}

    def answer(function: str, asked: dict[str, Any]) -> dict[str, Any] | None:
        if function == "pose_camera" and asked["name"] == "phone":
            count["phone"] += 1
            return {**posed(asked), "previous": {"pose": count["phone"]}}
        return None

    shop = Shop(answer)
    with FakeBlender(shop) as fake:
        call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=shots("phone", "tablet", "phone"),
        )
    restored = {asked["name"]: asked["state"] for f, asked in shop.calls if f == "restore_camera"}
    assert restored == {"phone": {"pose": 1}, "tablet": {"was": "tablet"}}


def test_a_profile_fills_in_the_optics_of_its_lens(tmp_path: Path) -> None:
    write_phone(tmp_path)
    shop = Shop()
    with FakeBlender(shop) as fake:
        call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=shots("phone", optics={"profile": "phone_one", "resolution_px": [400, 300]}),
        )
    pose = next(asked for function, asked in shop.calls if function == "pose_camera")
    assert pose == {
        "name": "phone",
        "profile": "phone_one",
        "lens": "main",
        "focal_length_mm": PHONE_LENS["focal_length_mm"],
        "sensor_width_mm": PHONE_LENS["sensor_width_mm"],
        "resolution_px": (400, 300),
        "f_number": PHONE_LENS["f_number"],
    }


@pytest.mark.parametrize(
    ("shot", "message"),
    [
        ({"optics": {"profile": "nope"}}, "unknown profile 'nope'"),
        ({"optics": {"profile": "phone_one", "lens": "tele"}}, "has no lens 'tele'"),
        ({"optics": {"lens": "main"}}, "lens, mode or zoom needs its profile"),
        ({"optics": {"resolution_px": [400, 200]}}, "shot 2 of 2 (camera 'phone'): resolution_px"),
        ({"aim": {"target_name": "box", "look_at_mm": [0, 0, 0]}}, "aim takes one of"),
        ({"aim": {"rotation_deg": [9, 0, 0], "frame_offset_pct": [9, 0]}}, "aim takes one of"),
        ({"focal_length_mm": 12}, "focal_length_mm"),
        ({"split": "train"}, "split needs a dataset"),
    ],
)
def test_a_bad_shot_renders_nothing(tmp_path: Path, shot: dict[str, Any], message: str) -> None:
    write_phone(tmp_path)
    shop = Shop()
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[{"camera_name": "phone"}, {"camera_name": "phone", **shot}],
        )
    assert failed
    assert message in text
    assert "render_image" not in shop.functions()
    assert "pose_camera" not in shop.functions()


def zoom_shop(tmp_path: Path) -> Shop:
    write_phone(tmp_path, {"main": ZOOM_LENS})

    def answer(function: str, asked: dict[str, Any]) -> dict[str, Any] | None:
        if function != "check_cameras":
            return None
        frame = {"sensor_width_mm": 36, "resolution_px": [6000, 4000]}
        names = {"profile": "phone_one", "lens": "main"}
        known = {"focal_length_mm": 24, "f_number": 2.8, "frame": frame, **names}
        return {"problems": [], "cameras": dict.fromkeys(asked["cameras"], known)}

    return Shop(answer)


def test_shots_zoom_the_lens_and_keep_the_aperture_of_the_shot_before(tmp_path: Path) -> None:
    shop = zoom_shop(tmp_path)
    zooms: list[dict[str, Any]] = [
        {"optics": {"focal_length_mm": 70}},
        {"optics": {"focal_length_mm": 24}, "f_number": 8},
        {"optics": {"focal_length_mm": 70}},
    ]
    with FakeBlender(shop) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[{"camera_name": "phone", **zoom} for zoom in zooms],
        )
    assert not failed, data
    posed_at = [asked for function, asked in shop.calls if function == "pose_camera"]
    assert [asked["f_number"] for asked in posed_at] == [4, 8, 8]
    assert {asked["lens"] for asked in posed_at} == {"main"}


def test_a_shot_that_cannot_be_zoomed_to_renders_nothing(tmp_path: Path) -> None:
    shop = zoom_shop(tmp_path)
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[*shots("phone"), *shots("phone", optics={"focal_length_mm": 100})],
        )
    assert failed
    assert "shot 2 of 2 (camera 'phone'): the lens zooms from 24 to 70 mm" in text
    assert shop.functions() == ["check_cameras"]


def test_unknown_cameras_and_targets_are_listed_before_anything_renders(tmp_path: Path) -> None:
    def answer(function: str, asked: dict[str, Any]) -> dict[str, Any] | None:
        if function == "check_cameras":
            assert asked == {"cameras": ["phone", "nope"], "targets": ["ghost"], "parents": []}
            return {"problems": ["camera 'nope' does not exist", "no target 'ghost'"]}
        return None

    shop = Shop(answer)
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[
                {"camera_name": "phone", "aim": {"target_name": "ghost"}},
                {"camera_name": "nope"},
                {"camera_name": "phone"},
            ],
        )
    assert failed
    assert "camera 'nope' does not exist" in text
    assert "no target 'ghost'" in text
    assert shop.functions() == ["check_cameras"]


def test_an_empty_list_is_refused(tmp_path: Path) -> None:
    with FakeBlender(Shop()) as fake:
        failed, _ = call_text(server_for(fake.port, tmp_path), "render_shots", shots=[])
    assert failed
    assert fake.requests == []


def test_a_failed_shot_stops_the_list_and_still_restores(tmp_path: Path) -> None:
    shop = Shop()

    def respond(request: dict[str, Any]) -> list[bytes]:
        function, asked = called(request)
        if function == "pose_camera" and asked.get("rotation_deg"):
            shop.calls.append((function, asked))
            return error("blender says no")(request)
        return shop(request)

    with FakeBlender(respond) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[
                {"camera_name": "phone"},
                {"camera_name": "phone", "aim": {"rotation_deg": [90, 0, 0]}},
                {"camera_name": "phone"},
            ],
        )
    assert failed
    assert "shot 2 of 3 (camera 'phone') failed" in text
    assert "blender says no" in text
    assert "0001.png" in text
    assert shop.functions()[-1] == "restore_camera"
    assert shop.functions().count("render_image") == 1


def test_a_target_that_lands_elsewhere_fails_the_shot(tmp_path: Path) -> None:
    def answer(function: str, asked: dict[str, Any]) -> dict[str, Any] | None:
        if function == "pose_camera":
            return {**posed(asked), "frame_offset_pct": [5, 5]}
        return None

    shop = Shop(answer)
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=shots("phone", aim={"look_at_mm": [0, 0, 0], "frame_offset_pct": [20, 10]}),
        )
    assert failed
    assert "frame_offset_pct" in text
    assert "no shot was rendered" in text
    assert shop.functions()[-1] == "restore_camera"


def test_shots_go_into_one_dataset_with_their_own_splits(tmp_path: Path) -> None:
    shop = Shop(dataset=True)
    with FakeBlender(shop) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[{"camera_name": "phone", "split": "val"}, {"camera_name": "phone"}],
            dataset="chairs",
            layout="yolo_detect",
            split="train",
        )
    assert not failed, data
    assert [shot["render"]["split"] for shot in data["shots"]] == ["val", "train"]
    assert [shot["render"]["number"] for shot in data["shots"]] == [1, 2]


def test_an_unknown_split_of_one_shot_renders_nothing(tmp_path: Path) -> None:
    shop = Shop(dataset=True)
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[{"camera_name": "phone"}, {"camera_name": "phone", "split": "nope"}],
            dataset="chairs",
            layout="yolo_detect",
        )
    assert failed
    assert "unknown split 'nope'" in text
    assert "pose_camera" not in shop.functions()


def test_a_layout_refuses_the_render_switches(tmp_path: Path) -> None:
    shop = Shop(dataset=True)
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=shots("phone"),
            dataset="chairs",
            layout="yolo_detect",
            depth=True,
        )
    assert failed
    assert "leave out depth" in text
    assert "pose_camera" not in shop.functions()


def test_a_layout_needs_a_dataset(tmp_path: Path) -> None:
    with FakeBlender(Shop()) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=shots("phone"),
            layout="yolo_detect",
        )
    assert failed
    assert "layout needs a dataset" in text
    assert fake.requests == []


def test_the_render_settings_apply_to_every_shot(tmp_path: Path) -> None:
    shop = Shop()
    with FakeBlender(shop) as fake:
        call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=shots("phone", "tablet"),
            engine="eevee",
            samples=8,
            masks=False,
            depth=True,
        )
    renders = [asked for function, asked in shop.calls if function == "render_image"]
    assert [asked["camera_name"] for asked in renders] == ["phone", "tablet"]
    for asked in renders:
        assert (asked["engine"], asked["samples"]) == ("BLENDER_EEVEE", 8)
        assert (asked["object_mask"], asked["depth"]) == (False, True)


def test_shots_without_a_split_share_one_split(tmp_path: Path) -> None:
    shop = Shop(dataset=True)
    with FakeBlender(shop) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[
                {"camera_name": "phone"},
                {"camera_name": "phone"},
                {"camera_name": "phone"},
                {"camera_name": "phone", "split": "val"},
            ],
            dataset="chairs",
            layout="yolo_detect",
        )
    assert not failed, data
    splits = [shot["render"]["split"] for shot in data["shots"]]
    assert splits == ["train", "train", "train", "val"]


def test_the_tool_text_warns_about_an_empty_val(tmp_path: Path) -> None:
    async def run() -> str:
        tools = await server_for(1, tmp_path).list_tools()
        return next(t.description or "" for t in tools if t.name == "render_shots")

    assert "empty val" in asyncio.run(run())


def opens_other_after(
    asks: int, first: dict[str, Any] = SHOP, then: dict[str, Any] = OTHER
) -> Answer:
    seen = {"asks": 0}

    def answer(function: str, _asked: dict[str, Any]) -> dict[str, Any] | None:
        if function != "current_project":
            return None
        seen["asks"] += 1
        return first if seen["asks"] <= asks else then

    return answer


def test_another_project_opened_between_shots_stops_the_list(tmp_path: Path) -> None:
    shop = Shop(opens_other_after(2))
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path), "render_shots", shots=shots("phone", "phone")
        )
    assert failed
    assert "shot 2 of 2 (camera 'phone') failed" in text
    assert "the open project changed from shop to other" in text
    assert "0001.png" in text
    assert "the cameras were not put back" in text
    assert shop.functions().count("pose_camera") == 1
    assert "restore_camera" not in shop.functions()


def test_another_project_opened_after_the_last_shot_keeps_the_cameras_as_they_are(
    tmp_path: Path,
) -> None:
    shop = Shop(opens_other_after(3))
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path), "render_shots", shots=shots("phone", "phone")
        )
    assert failed
    assert "the open project changed from shop to other" in text
    assert "the cameras were not put back" in text
    assert "failed" not in text
    assert shop.functions().count("render_image") == 2
    assert "restore_camera" not in shop.functions()


def test_an_untitled_scene_is_named_in_the_error(tmp_path: Path) -> None:
    untitled = {"name": None, "path": None, "object_count": 1}
    with FakeBlender(Shop(opens_other_after(2, first=untitled, then=SHOP))) as fake:
        _, text = call_text(
            server_for(fake.port, tmp_path), "render_shots", shots=shots("phone", "phone")
        )
    assert "changed from untitled to shop" in text


def test_another_project_opened_before_the_first_shot_moves_no_camera(tmp_path: Path) -> None:
    shop = Shop(opens_other_after(1))
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path), "render_shots", shots=shots("phone")
        )
    assert failed
    assert "the open project changed from shop to other" in text
    assert "no shot was rendered" in text
    assert "not put back" not in text
    assert shop.functions().count("current_project") == 2


def test_an_orbit_around_an_object_asks_blender_for_its_centre_only(tmp_path: Path) -> None:
    def answer(function: str, asked: dict[str, Any]) -> dict[str, Any] | None:
        if function == "target_centre":
            assert asked == {"target_name": "chair"}
            return {"centre_mm": [0, 0, 450]}
        return None

    shop = Shop(answer)
    with FakeBlender(shop) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "orbit_shots",
            camera_name="phone",
            aim={"target_name": "chair"},
            distance_mm=2000,
            height_mm=1200,
            count=4,
        )
    assert not failed, data
    assert shop.functions() == ["target_centre"]
    assert "mark_scene" not in fake.requests[0]["code"]
    assert data["shots"][0] == {
        "camera_name": "phone",
        "location_mm": [0, -2000, 1200],
        "aim": {"target_name": "chair"},
    }
    assert [shot["location_mm"] for shot in data["shots"][1:]] == [
        [2000, 0, 1200],
        [0, 2000, 1200],
        [-2000, 0, 1200],
    ]


def test_an_orbit_around_a_point_needs_no_blender(tmp_path: Path) -> None:
    failed, data = call(
        server_for(1, tmp_path),
        "orbit_shots",
        camera_name="phone",
        aim={"look_at_mm": [0, 0, 500], "frame_offset_pct": [10, 0]},
        distance_mm=1000,
        height_mm=800,
        count=3,
        span_deg=90,
        optics={"profile": "phone_one"},
        f_number=2.8,
    )
    assert not failed, data
    assert [shot["location_mm"] for shot in data["shots"]] == [
        [0, -1000, 800],
        [707.107, -707.107, 800],
        [1000, 0, 800],
    ]
    assert data["shots"][1] == {
        "camera_name": "phone",
        "location_mm": [707.107, -707.107, 800],
        "aim": {"look_at_mm": [0, 0, 500], "frame_offset_pct": [10, 0]},
        "optics": {"profile": "phone_one", "lens": "main"},
        "f_number": 2.8,
    }


@pytest.mark.parametrize(
    "aim",
    [
        {},
        {"target_name": "chair", "look_at_mm": [0, 0, 0]},
        {"frame_offset_pct": [10, 0]},
        {"rotation_deg": [90, 0, 0]},
    ],
)
def test_an_orbit_goes_around_exactly_one_target(tmp_path: Path, aim: dict[str, Any]) -> None:
    failed, text = call_text(
        server_for(1, tmp_path),
        "orbit_shots",
        camera_name="phone",
        distance_mm=1000,
        height_mm=800,
        count=3,
        aim=aim,
    )
    assert failed
    assert "aim takes target_name or look_at_mm" in text


@pytest.mark.parametrize(
    "optics", [{"profile": "phone_one"}, {"focal_length_mm": 12, "resolution_px": [40, 30]}]
)
def test_an_orbit_can_be_rendered_as_it_is(tmp_path: Path, optics: dict[str, Any]) -> None:
    write_phone(tmp_path)
    shop = Shop()
    with FakeBlender(shop) as fake:
        server = server_for(fake.port, tmp_path)
        _, orbit = call(
            server,
            "orbit_shots",
            camera_name="phone",
            aim={"look_at_mm": [0, 0, 500]},
            optics=optics,
            distance_mm=1000,
            height_mm=800,
            count=3,
        )
        failed, data = call(server, "render_shots", shots=orbit["shots"])
    assert not failed, data
    assert len(data["shots"]) == 3


def test_parents_are_checked_with_the_cameras_and_sent_with_the_pose(tmp_path: Path) -> None:
    shop = Shop()
    with FakeBlender(shop) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[
                {"camera_name": "phone", "parent_name": "rig"},
                {"camera_name": "phone", "parent_name": ""},
                {"camera_name": "phone", "parent_name": "rig"},
            ],
        )
    assert not failed, data
    checked = next(asked for function, asked in shop.calls if function == "check_cameras")
    assert checked["parents"] == [["phone", "rig"]]
    poses = [asked for function, asked in shop.calls if function == "pose_camera"]
    assert [pose["parent_name"] for pose in poses] == ["rig", "", "rig"]


def test_each_shot_crops_from_the_full_frame_left_by_the_one_before(tmp_path: Path) -> None:
    shop = Shop()
    with FakeBlender(shop) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[
                {"camera_name": "phone", "crop": {"aspect_ratio": [16, 9]}},
                {"camera_name": "phone", "optics": {"resolution_px": [800, 600]}},
                {"camera_name": "tablet", "crop": {"aspect_ratio": 1}},
                {"camera_name": "phone", "crop": {"aspect_ratio": 1}},
                {"camera_name": "phone", "crop": "none"},
            ],
        )
    assert not failed, data
    poses = [asked for function, asked in shop.calls if function == "pose_camera"]
    assert [pose["resolution_px"] for pose in poses] == [
        (400, 225),
        (800, 450),
        (300, 300),
        (600, 600),
        (800, 600),
    ]
    assert {pose["profile"] for pose in poses} == {"pixel"}


def test_a_crop_that_does_not_fit_in_a_later_shot_renders_nothing(tmp_path: Path) -> None:
    shop = Shop()
    with FakeBlender(shop) as fake:
        failed, text = call_text(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[
                {"camera_name": "phone", "crop": {"size_px": [300, 200]}},
                {"camera_name": "phone", "optics": {"resolution_px": [200, 150]}},
            ],
        )
    assert failed
    assert "shot 2 of 2 (camera 'phone'): the crop 300 x 200 is larger" in text
    assert shop.functions() == ["check_cameras"]


def test_each_shot_stays_upright_until_one_turns_it_back(tmp_path: Path) -> None:
    shop = Shop()
    with FakeBlender(shop) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "render_shots",
            shots=[
                {"camera_name": "phone", "portrait": True},
                {"camera_name": "phone", "crop": {"aspect_ratio": 1}},
                {"camera_name": "phone", "crop": "none", "portrait": False},
            ],
        )
    assert not failed, data
    poses = [asked for function, asked in shop.calls if function == "pose_camera"]
    assert [pose["resolution_px"] for pose in poses] == [(300, 400), (300, 300), (400, 300)]
    assert all("portrait" not in pose for pose in poses)


def test_an_orbit_copies_portrait_into_every_shot(tmp_path: Path) -> None:
    with FakeBlender(Shop()) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "orbit_shots",
            camera_name="phone",
            distance_mm=2000,
            height_mm=900,
            count=3,
            aim={"look_at_mm": [0, 0, 0]},
            portrait=True,
        )
    assert not failed, data
    assert [shot["portrait"] for shot in data["shots"]] == [True] * 3


def test_an_orbit_copies_the_crop_into_every_shot(tmp_path: Path) -> None:
    shop = Shop()
    with FakeBlender(shop) as fake:
        server = server_for(fake.port, tmp_path)
        _, made = call(
            server,
            "orbit_shots",
            camera_name="phone",
            distance_mm=1000,
            height_mm=500,
            count=2,
            aim={"look_at_mm": [0, 0, 0]},
            crop={"aspect_ratio": [1, 1]},
        )
        failed, data = call(server, "render_shots", shots=made["shots"])
    assert not failed, data
    poses = [asked for function, asked in shop.calls if function == "pose_camera"]
    assert [pose["resolution_px"] for pose in poses] == [(300, 300), (300, 300)]
