from pathlib import Path
from typing import Any

import bpy

MARK = "syren_info"


def current_project(**_options: object) -> dict[str, Any]:
    return {**_identity(), "object_count": len(bpy.data.objects)}


def new_project(path: str, version: str, **_options: object) -> dict[str, Any]:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True, load_ui=False)
    return save_project(path, version)


def open_project(path: str, **_options: object) -> dict[str, Any]:
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    return _identity()


def save_project(
    path: str | None = None, version: str | None = None, **_options: object
) -> dict[str, Any]:
    if version is not None:
        mark_scene(version)
    if path is None:
        bpy.ops.wm.save_mainfile()
    else:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=path)
    return _identity()


def mark_scene(version: str) -> None:
    scene: Any = bpy.context.scene
    scene[MARK] = {"origin": _origin() or _first_origin(), "version": version}


def _origin() -> str | None:
    scenes: Any = bpy.data.scenes
    marks = (scene.get(MARK) for scene in scenes if scene.library is None)
    # anyone can edit a custom property
    origins = (mark.get("origin") for mark in marks if hasattr(mark, "get"))
    return next((origin for origin in origins if origin in {"created", "edited"}), None)


def _first_origin() -> str:
    path = Path(bpy.data.filepath)
    # the same rule as syren.projects, which cannot be imported here
    has_manifest = path.parent.name == path.stem and (path.parent / "manifest.json").is_file()
    return "created" if has_manifest or not bpy.data.filepath else "edited"


def _identity() -> dict[str, Any]:
    path = bpy.data.filepath
    return {
        "name": Path(path).stem or None,
        "path": path or None,
        "blender_version": bpy.app.version_string,
        "origin": _origin(),
    }
