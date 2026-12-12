from pathlib import Path
from typing import Any

import bpy


def current_project(**_options: object) -> dict[str, Any]:
    return {**_identity(), "object_count": len(bpy.data.objects)}


def new_project(path: str, **_options: object) -> dict[str, Any]:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True, load_ui=False)
    return save_project(path)


def open_project(path: str, **_options: object) -> dict[str, Any]:
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    return _identity()


def save_project(path: str | None = None, **_options: object) -> dict[str, Any]:
    if path is None:
        bpy.ops.wm.save_mainfile()
    else:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=path)
    return _identity()


def _identity() -> dict[str, Any]:
    path = bpy.data.filepath
    return {
        "name": Path(path).stem or None,
        "path": path or None,
        "blender_version": bpy.app.version_string,
    }
