import os
import re
import shutil
import sys
from pathlib import Path

USUAL_PLACES = {
    "win32": (
        (
            Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Blender Foundation",
            "Blender */blender.exe",
        ),
        (Path("C:/Program Files (x86)/Steam/steamapps/common"), "Blender/blender.exe"),
    ),
    "darwin": (
        (Path("/Applications"), "Blender*.app/Contents/MacOS/Blender"),
        (Path.home() / "Applications", "Blender*.app/Contents/MacOS/Blender"),
    ),
    "linux": (
        (Path("/opt"), "blender*/blender"),
        (Path.home(), "blender*/blender"),
    ),
}


def find_blender(configured: Path | None) -> Path:
    if configured is not None:
        if not configured.is_file():
            raise ValueError(f"blender_bin is set to {configured}, but there is no such file")
        return configured
    on_path = shutil.which("blender")
    if on_path:
        return Path(on_path)
    found = [
        (_numbers(str(path.relative_to(folder))), path)
        for folder, pattern in USUAL_PLACES.get(sys.platform, ())
        for path in folder.glob(pattern)
    ]
    if not found:
        raise ValueError(
            "Blender was not found. Install it from https://www.blender.org/download/, or say "
            "where it is: syren config set blender_bin <path of the Blender program>"
        )
    return max(found)[1]


def _numbers(text: str) -> list[int]:
    return [int(number) for number in re.findall(r"\d+", text)]
