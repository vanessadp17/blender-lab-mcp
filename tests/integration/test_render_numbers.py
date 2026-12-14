import json
import threading
from pathlib import Path
from typing import Any

from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_call
from syren.rendering import RenderOptions, render_image

ROUNDS = 3


def small_scene(client: BlenderClient) -> None:
    box = {"name": "box", "size_mm": (500, 500, 500), "location_mm": (0, 0, 0)}
    client.execute(build_call("syren.blender_side.objects", "create_box", **box))
    camera = {
        "name": "cam",
        "location_mm": (0, -3000, 1000),
        "focal_length_mm": 6.9,
        "sensor_width_mm": 9.6,
        "resolution_px": (16, 12),
        "target_name": "box",
    }
    client.execute(build_call("syren.blender_side.camera", "create_camera", **camera))


def test_two_blenders_rendering_into_one_project_never_share_a_number(
    two_blender_clients: list[BlenderClient], tmp_path: Path
) -> None:
    for client in two_blender_clients:
        small_scene(client)
    gate = threading.Barrier(len(two_blender_clients))
    results: list[dict[str, Any]] = []
    errors: list[Exception] = []

    def renders(client: BlenderClient) -> None:
        for _ in range(ROUNDS):
            gate.wait()
            try:
                options = RenderOptions(samples=1, needs=frozenset())
                results.append(render_image(client, tmp_path, options, 120.0))
            except Exception as exc:  # the main thread reports it
                errors.append(exc)

    threads = [threading.Thread(target=renders, args=(c,)) for c in two_blender_clients]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    numbers = sorted(info["number"] for info in results)
    assert numbers == list(range(1, 2 * ROUNDS + 1))
    folder = tmp_path / "untitled"
    for number in numbers:
        metadata = json.loads((folder / f"{number:04d}.json").read_text())
        assert metadata["image"] == f"{number:04d}.png"
    assert len(list(folder.glob("*.png"))) == 2 * ROUNDS
