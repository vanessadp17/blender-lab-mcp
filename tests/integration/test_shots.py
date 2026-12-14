import json
from pathlib import Path

import pytest

from syren.bridge.client import BlenderClient
from syren.config import Settings
from syren.mcp_server import create_server
from tests.mcp_helpers import call


def test_three_shots_of_one_camera_each_write_their_own_image_and_json(
    blender_client: BlenderClient,
) -> None:
    server = create_server(Settings(), blender_client)
    _, table = call(server, "create_object", name="shot_table", size_mm=[1200, 750, 740])
    _, camera = call(
        server,
        "create_camera",
        name="shot_phone",
        focal_length_mm=6.9,
        sensor_width_mm=9.6,
        resolution_px=[64, 48],
        location_mm=[0, -4000, 1000],
        target_name=table["name"],
    )
    name = camera["name"]
    failed, data = call(
        server,
        "render_shots",
        samples=1,
        shots=[
            {"camera_name": name, "location_mm": [2000, -3000, 1500]},
            {"camera_name": name, "focal_length_mm": 15, "resolution_px": [32, 32]},
            {"camera_name": name, "rotation_deg": [80, 0, 10]},
        ],
    )
    assert not failed, data
    metadata = [json.loads(Path(s["render"]["metadata_path"]).read_text()) for s in data["shots"]]
    images = {Path(shot["render"]["image_path"]) for shot in data["shots"]}
    assert len(images) == 3
    assert all(image.read_bytes().startswith(b"\x89PNG") for image in images)
    assert metadata[0]["camera"]["location_mm"] == pytest.approx([2000, -3000, 1500])
    assert metadata[0]["target"]["name"] == table["name"]
    assert metadata[1]["camera"]["focal_length_mm"] == pytest.approx(15)
    assert metadata[1]["camera"]["resolution_px"] == [32, 32]
    assert metadata[2]["target"] is None

    _, cameras = call(server, "list_cameras")
    restored = next(c for c in cameras["cameras"] if c["name"] == name)
    assert restored["location_mm"] == pytest.approx([0, -4000, 1000])
    assert restored["focal_length_mm"] == pytest.approx(6.9)


def test_an_orbit_around_an_object_renders_from_every_side(blender_client: BlenderClient) -> None:
    server = create_server(Settings(), blender_client)
    _, crate = call(
        server, "create_object", name="orbit_crate", size_mm=[600, 600, 600], location_mm=[0, 0, 0]
    )
    _, camera = call(
        server,
        "create_camera",
        name="orbit_phone",
        focal_length_mm=6.9,
        sensor_width_mm=9.6,
        resolution_px=[32, 24],
        location_mm=[0, -3000, 1200],
        target_name=crate["name"],
    )
    failed, made = call(
        server,
        "orbit_shots",
        camera_name=camera["name"],
        target_name=crate["name"],
        distance_mm=2500,
        height_mm=1200,
        count=4,
    )
    assert not failed, made
    failed, data = call(server, "render_shots", samples=1, shots=made["shots"])
    assert not failed, data
    for shot in data["shots"]:
        x, y, z = shot["camera"]["location_mm"]
        assert (x**2 + y**2) ** 0.5 == pytest.approx(2500)
        assert z == pytest.approx(1200)
        assert shot["camera"]["target_fully_in_frame"] is True
