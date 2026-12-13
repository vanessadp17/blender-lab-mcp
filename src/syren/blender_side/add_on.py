import tomllib
from pathlib import Path
from typing import Any

import bpy


def add_on_state(repo: str, name: str) -> dict[str, Any]:
    preferences = bpy.context.preferences
    version = None
    for candidate in preferences.extensions.repos:
        manifest = Path(candidate.directory) / name / "blender_manifest.toml"
        if candidate.module == repo and manifest.is_file():
            version = tomllib.loads(manifest.read_text(encoding="utf-8"))["version"]
    return {
        "version": version,
        "enabled": f"bl_ext.{repo}.{name}" in preferences.addons,
        "online_access": bpy.app.online_access,
        "config_dir": bpy.utils.user_resource("CONFIG"),
    }
