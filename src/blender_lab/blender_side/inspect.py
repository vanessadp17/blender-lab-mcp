from typing import Any

import bpy


def list_objects(**_options: object) -> dict[str, Any]:
    objects = sorted(bpy.context.scene.objects, key=lambda obj: obj.name)
    return {
        "objects": [
            {
                "name": obj.name,
                "type": obj.type,
                "parent_name": obj.parent.name if obj.parent else None,
                "label": obj.get("label"),
            }
            for obj in objects
        ]
    }
