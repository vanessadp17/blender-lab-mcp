from pathlib import Path
from typing import Any

from PIL import Image

from syren.dataset.state import write_json

SAMPLE_CAMERA: dict[str, Any] = {
    "name": "phone",
    "profile": None,
    "lens": None,
    "mode": None,
    "zoom": None,
    "digital_zoom": None,
    "f_number": None,
    "focus_distance_mm": None,
    "matrix_world": [[1, 0, 0, 0], [0, 0, -1, -3000], [0, 1, 0, 1000], [0, 0, 0, 1]],
    "location_mm": [0, -3000, 1000],
    "focal_length_mm": 6.9,
    "sensor_width_mm": 9.6,
    "sensor_height_mm": 3.2,
    "resolution_px": [3, 1],
    "rendered_px": [3, 1],
    "frame": {
        "sensor_width_mm": 9.6,
        "resolution_px": [3, 1],
        "portrait": False,
        "crop": None,
        "detail_width_px": None,
    },
    "intrinsics_px": {"fx": 2.15625, "fy": 2.15625, "cx": 1.5, "cy": 0.5},
}
SAMPLE_TARGET = {"name": "table 1", "point_mm": [0, 0, 1000], "frame_offset_pct": [0, 0]}


def write_samples(folder: Path) -> list[Path]:
    folder.mkdir()
    size = (3, 1)
    paths: list[Path] = []
    # the second adds a label and the third has no masks, the two cases scripts tend to miss
    for number, labels in enumerate((["chair", "table"], ["chair", "lamp"], []), 1):
        stem = f"{number:04d}"
        Image.new("RGB", size, (80 * number, 120, 160)).save(folder / f"{stem}.png")
        render: dict[str, Any] = {
            "image": f"{stem}.png",
            "camera": SAMPLE_CAMERA,
            "target": SAMPLE_TARGET,
        }
        if labels:
            render |= {
                "mask": f"{stem}_mask.png",
                "object_mask": f"{stem}_objects.png",
                "labels": {label: i for i, label in enumerate(labels, 1)},
                "objects": [
                    {
                        "id": i,
                        "name": f"{label} 1",
                        "label": label,
                        "parent_id": None,
                        "full_box_px": [i, 0, i + 1, 1],
                        "box_px": [i, 0, i + 1, 1],
                    }
                    for i, label in enumerate(labels, 1)
                ],
            }
            Image.frombytes("L", size, bytes([0, 1, 2])).save(folder / f"{stem}_mask.png")
            wide = bytes([0, 0, 1, 0, 2, 0])
            Image.frombytes("I;16", size, wide).save(folder / f"{stem}_objects.png")
        if number == 1:
            render |= {
                "depth": f"{stem}_depth.png",
                "depth_unit_mm": 0.5,
                "normals": f"{stem}_normals.png",
            }
            Image.new("I;16", size, 6000).save(folder / render["depth"])
            Image.new("RGB", size, (128, 128, 255)).save(folder / render["normals"])
        paths.append(folder / f"{stem}.json")
        write_json(paths[-1], render)
    return paths
