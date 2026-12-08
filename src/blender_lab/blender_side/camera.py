import math
from typing import Any

import bpy


def create_camera(
    name: str,
    location_mm: tuple[float, float, float],
    focal_length_mm: float,
    sensor_width_mm: float,
    resolution_px: tuple[int, int],
    **_options: object,
) -> dict[str, Any]:
    scene = bpy.context.scene
    unit = 1000 * scene.unit_settings.scale_length
    width_px, height_px = resolution_px
    data = bpy.data.cameras.new(name)
    data.lens = focal_length_mm
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = sensor_width_mm
    data.sensor_height = sensor_width_mm * height_px / width_px
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = tuple(value / unit for value in location_mm)
    scene.render.resolution_x = width_px
    scene.render.resolution_y = height_px
    scene.render.resolution_percentage = 100
    scene.camera = obj
    bpy.context.view_layer.update()
    return {
        "name": obj.name,
        "location_mm": [value * unit for value in obj.location],
        "focal_length_mm": data.lens,
        "sensor_width_mm": data.sensor_width,
        "sensor_height_mm": data.sensor_height,
        "resolution_px": [scene.render.resolution_x, scene.render.resolution_y],
        "fov_deg": [
            math.degrees(data.angle_x),
            math.degrees(data.angle_y),
        ],
    }
