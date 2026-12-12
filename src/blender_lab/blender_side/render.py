import json
import re
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import bpy

GPU_TYPES = ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI")
MAX_LABELS = 255
MAX_OBJECTS = 32767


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
    labels, numbers = _label_ids(scene)
    project, image_path, number = _next_image(out_dir, extension)
    width_px, height_px = (int(v) for v in camera.get("resolution_px", _scene_size(scene)))
    saved = _snapshot(scene, settings)
    try:
        _configure(
            scene, camera, image_path, (width_px, height_px), (file_format, settings), engine
        )
        _set_samples(scene, engine, samples, device)
        bpy.ops.render.render(write_still=True)
        masks = _write_masks(scene, image_path, labels, numbers) if labels else (None, None)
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
        "mask": masks[0] and masks[0].name,
        "object_mask": masks[1] and masks[1].name,
        "labels": labels,
        "objects": _labelled_objects(numbers),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2))
    return {
        "image_path": str(image_path),
        "metadata_path": str(metadata_path),
        "mask_path": masks[0] and str(masks[0]),
        "object_mask_path": masks[1] and str(masks[1]),
        "number": number,
        "project": project,
        "format": file_format,
        "engine": engine,
        "resolution_px": [width_px, height_px],
    }


def _label_ids(scene: Any) -> tuple[dict[str, int], dict[Any, int]]:
    labelled = sorted((o for o in scene.objects if o.get("label")), key=lambda o: o.name_full)
    names = sorted({str(o["label"]) for o in labelled})
    if len(names) > MAX_LABELS or len(labelled) > MAX_OBJECTS:
        raise ValueError(
            f"masks hold at most {MAX_LABELS} labels and {MAX_OBJECTS} labelled objects, "
            f"this scene has {len(names)} and {len(labelled)}"
        )
    return (
        {name: number for number, name in enumerate(names, 1)},
        {obj: number for number, obj in enumerate(labelled, 1)},
    )


def _owner(obj: Any, numbers: dict[Any, int]) -> Any:
    while obj is not None and obj not in numbers:
        obj = obj.parent
    return obj


def _labelled_objects(numbers: dict[Any, int]) -> list[dict[str, Any]]:
    return [
        {
            "id": number,
            "name": obj.name,
            "label": str(obj["label"]),
            "parent_id": numbers.get(_owner(obj.parent, numbers)),
        }
        for obj, number in numbers.items()
    ]


def _write_masks(
    scene: Any, image_path: Path, labels: dict[str, int], numbers: dict[Any, int]
) -> tuple[Path, Path]:
    owners = {obj: _owner(obj, numbers) for obj in scene.objects}
    label_ids = {obj: labels[str(owner["label"])] for obj, owner in owners.items() if owner}
    object_ids = {obj: numbers[owner] for obj, owner in owners.items() if owner}
    paths = (
        image_path.with_name(f"{image_path.stem}_mask.png"),
        image_path.with_name(f"{image_path.stem}_objects.png"),
    )
    kept = {obj: obj.pass_index for obj in bpy.data.objects}
    try:
        with _exact_scene(scene) as (exact, tree, layers):
            exact.view_layers[0].use_pass_object_index = True
            divide = _maths(tree, "DIVIDE", layers.outputs["Object Index"], 1)
            _connect_output(tree, divide.outputs[0])
            for path, ids, depth in zip(paths, (label_ids, object_ids), (8, 16), strict=True):
                for obj in kept:
                    obj.pass_index = ids.get(obj, 0)
                divide.inputs[1].default_value = 2**depth - 1
                _render_png(exact, path, "BW", depth)
    finally:
        for obj, index in kept.items():
            obj.pass_index = index
    return paths


@contextmanager
def _exact_scene(scene: Any) -> Generator[tuple[Any, Any, Any]]:
    dof = scene.camera.data.dof
    use_dof = dof.use_dof
    exact = scene.copy()
    tree: Any = bpy.data.node_groups.new("exact", "CompositorNodeTree")
    try:
        dof.use_dof = False
        _configure_exact(exact)
        tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        layers = tree.nodes.new("CompositorNodeRLayers")
        layers.scene = exact
        exact.compositing_node_group = tree
        yield exact, tree, layers
    finally:
        dof.use_dof = use_dof
        bpy.data.scenes.remove(exact)
        bpy.data.node_groups.remove(tree)


def _configure_exact(scene: Any) -> None:
    render, cycles, image = scene.render, scene.cycles, scene.render.image_settings
    render.engine = "CYCLES"
    cycles.device = "CPU"
    cycles.samples = 1
    cycles.use_layer_samples = "IGNORE"
    cycles.use_denoising = False
    # a narrow filter puts the only sample at the pixel centre
    cycles.pixel_filter_type = "BOX"
    cycles.filter_width = 0.01
    render.use_motion_blur = False
    render.use_sequencer = False
    render.use_stamp = False
    render.use_compositing = True
    render.compositor_device = "CPU"
    render.compositor_precision = "FULL"
    render.dither_intensity = 0
    image.file_format = "PNG"
    image.color_management = "OVERRIDE"
    image.view_settings.view_transform = "Raw"
    image.view_settings.exposure = 0
    image.view_settings.gamma = 1


def _maths(tree: Any, operation: str, value: Any, other: float) -> Any:
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = operation
    tree.links.new(value, node.inputs[0])
    node.inputs[1].default_value = other
    return node


def _connect_output(tree: Any, value: Any) -> None:
    tree.links.new(value, tree.nodes.new("NodeGroupOutput").inputs[0])


def _render_png(scene: Any, path: Path, color_mode: str, color_depth: int) -> None:
    image = scene.render.image_settings
    image.color_mode = color_mode
    image.color_depth = str(color_depth)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True, scene=scene.name)


def _next_image(out_dir: str, extension: str) -> tuple[str, Path, int]:
    project = Path(bpy.data.filepath).stem or "untitled"
    folder = Path(out_dir) / project
    folder.mkdir(parents=True, exist_ok=True)
    used = (re.fullmatch(r"(\d{4,})(?:_mask|_objects)?", p.stem) for p in folder.iterdir())
    number = max((int(match[1]) for match in used if match), default=0) + 1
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
