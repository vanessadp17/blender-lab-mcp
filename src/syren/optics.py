from collections.abc import Mapping
from pathlib import Path
from typing import Any

from syren import profiles

OPTICS = {"focal_length_mm", "sensor_width_mm", "resolution_px", "f_number"}


def with_profile(profiles_dir: Path, given: Mapping[str, Any]) -> dict[str, Any]:
    if "profile" not in given:
        return dict(given)
    lens = given.get("lens", "main")
    chosen = profiles.load_lens(profiles_dir, given["profile"], lens)
    return chosen.model_dump(include=OPTICS) | dict(given) | {"lens": lens}
