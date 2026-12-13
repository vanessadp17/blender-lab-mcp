from typing import Any

import bpy


def probe(**_options: object) -> dict[str, Any]:
    units = bpy.context.scene.unit_settings
    return {
        "blender_version": bpy.app.version_string,
        "unit_system": units.system,
        "scale_length": units.scale_length,
        "length_unit": units.length_unit,
    }


def uncovered_probe(value: int) -> int:
    return value + 1
