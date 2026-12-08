import json
import re
from pathlib import Path
from typing import Any

import bpy

GPU_TYPES = ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI")


def render_image(
    out_dir: str,
    file_format: str,
    extension: str,
    settings: dict[str, int],
    engine: str,
    samples: int,
    device: str,
    camera_name: str | None = None,
    **_options: object,
) -> dict[str, Any]:
    scene = bpy.context.scene
    camera = _find_camera(scene, camera_name)
    project, image_path, number = _next_image(out_dir, extension)
    width_px, height_px = (int(v) for v in camera.get("resolution_px", _scene_size(scene)))
    saved = _snapshot(scene, settings)
    try:
        _configure(
            scene, camera, image_path, (width_px, height_px), (file_format, settings), engine
        )
        _set_samples(scene, engine, samples, device)
        bpy.ops.render.render(write_still=True)
    finally:
        _restore(scene, saved)

    metadata_path = image_path.with_suffix(".json")
    metadata = {
        "image": image_path.name,
        "format": file_format,
        "engine": engine,
        "samples": samples,
        "device": device,
        "blender_version": bpy.app.version_string,
        "camera": _describe(camera, width_px, height_px),
        "target": _target(camera),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2))
    return {
        "image_path": str(image_path),
        "metadata_path": str(metadata_path),
        "number": number,
        "project": project,
        "format": file_format,
        "engine": engine,
        "resolution_px": [width_px, height_px],
    }


def _next_image(out_dir: str, extension: str) -> tuple[str, Path, int]:
    project = Path(bpy.data.filepath).stem or "untitled"
    folder = Path(out_dir) / project
    folder.mkdir(parents=True, exist_ok=True)
    numbers = [int(p.stem) for p in folder.iterdir() if re.fullmatch(r"\d{4,}", p.stem)]
    number = max(numbers, default=0) + 1
    return project, folder / f"{number:04d}{extension}", number


def _snapshot(scene: Any, settings: dict[str, int]) -> dict[str, Any]:
    render, image = scene.render, scene.render.image_settings
    return {
        "camera": scene.camera,
        "engine": render.engine,
        "filepath": render.filepath,
        "use_file_extension": render.use_file_extension,
        "resolution": (render.resolution_x, render.resolution_y),
        "file_format": image.file_format,
        "image": {name: getattr(image, name) for name in settings},
        "device": scene.cycles.device,
        "cycles_samples": scene.cycles.samples,
        "eevee_samples": scene.eevee.taa_render_samples,
    }


def _configure(
    scene: Any,
    camera: Any,
    image_path: Path,
    size: tuple[int, int],
    image_format: tuple[str, dict[str, int]],
    engine: str,
) -> None:
    render, image = scene.render, scene.render.image_settings
    scene.camera = camera
    render.engine = engine
    render.resolution_x, render.resolution_y = size
    render.use_file_extension = False
    render.filepath = str(image_path)
    image.file_format, settings = image_format
    for name, value in settings.items():
        setattr(image, name, value)


def _set_samples(scene: Any, engine: str, samples: int, device: str) -> None:
    if engine == "CYCLES":
        scene.cycles.samples = samples
        scene.cycles.device = "CPU"
        if device == "GPU":
            _use_gpu()
            scene.cycles.device = "GPU"
    elif engine == "BLENDER_EEVEE":
        scene.eevee.taa_render_samples = samples


def _restore(scene: Any, saved: dict[str, Any]) -> None:
    render, image = scene.render, scene.render.image_settings
    scene.camera = saved["camera"]
    render.engine = saved["engine"]
    render.filepath = saved["filepath"]
    render.use_file_extension = saved["use_file_extension"]
    render.resolution_x, render.resolution_y = saved["resolution"]
    image.file_format = saved["file_format"]
    for name, value in saved["image"].items():
        setattr(image, name, value)
    scene.cycles.device = saved["device"]
    scene.cycles.samples = saved["cycles_samples"]
    scene.eevee.taa_render_samples = saved["eevee_samples"]


def _find_camera(scene: Any, name: str | None) -> Any:
    if name is None:
        if scene.camera is None:
            raise ValueError("the scene has no camera")
        return scene.camera
    camera = bpy.data.objects.get(name)
    if camera is None:
        raise ValueError(f"camera {name!r} does not exist")
    if camera.type != "CAMERA":
        raise ValueError(f"{name!r} is not a camera")
    return camera


def _scene_size(scene: Any) -> tuple[int, int]:
    render = scene.render
    return (
        render.resolution_x * render.resolution_percentage // 100,
        render.resolution_y * render.resolution_percentage // 100,
    )


def _use_gpu() -> None:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in GPU_TYPES:
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.refresh_devices()
        devices = [d for d in prefs.devices if d.type == kind]
        if devices:
            for device in devices:
                device.use = True
            return
    raise ValueError("no gpu device is available for cycles")


def _describe(camera: Any, width_px: int, height_px: int) -> dict[str, Any]:
    unit = 1000 * bpy.context.scene.unit_settings.scale_length
    data = camera.data
    matrix = [[camera.matrix_world[row][col] for col in range(4)] for row in range(4)]
    for row in matrix[:3]:
        row[3] *= unit
    focal_px = data.lens / data.sensor_width * width_px
    return {
        "name": camera.name,
        "profile": camera.get("profile"),
        "lens": camera.get("lens"),
        "f_number": camera.get("f_number"),
        "focus_distance_mm": camera.get("focus_distance_mm"),
        "matrix_world": matrix,
        "location_mm": [matrix[row][3] for row in range(3)],
        "focal_length_mm": data.lens,
        "sensor_width_mm": data.sensor_width,
        "sensor_height_mm": data.sensor_height,
        "resolution_px": [width_px, height_px],
        "intrinsics_px": {"fx": focal_px, "fy": focal_px, "cx": width_px / 2, "cy": height_px / 2},
    }


def _target(camera: Any) -> dict[str, Any] | None:
    if "target_mm" not in camera:
        return None
    return {
        "name": camera.get("target_name"),
        "point_mm": list(camera["target_mm"]),
        "frame_offset_pct": list(camera["frame_offset_pct"]),
    }
