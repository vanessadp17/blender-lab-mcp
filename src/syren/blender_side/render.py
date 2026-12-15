import json
import math
import re
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import bpy

GPU_TYPES = ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI")
MAX_LABELS = 255
MAX_OBJECTS = 32767
DEPTH_UNIT_MM = 0.5
# blender renders no fewer pixels a side
MIN_SIDE = 4
SHAPES = ("MESH", "CURVE", "SURFACE", "FONT", "META")
NUMBERED = r"(\d{4,})(?:_[a-z]+)?"


def render_image(
    out_dir: str,
    file_format: str,
    extension: str,
    settings: dict[str, int],
    engine: str,
    samples: int,
    device: str,
    camera_name: str | None = None,
    object_mask: bool = True,
    depth: bool = False,
    normals: bool = False,
    boxes: bool = False,
    **_options: object,
) -> dict[str, Any]:
    scene = bpy.context.scene
    camera = _find_camera(scene, camera_name)
    labels, numbers = _label_ids(scene)
    size, enlarge = _rendered_size(camera, _image_size(scene, camera))
    if enlarge is not None:
        enlarge["quality"] = settings.get("quality", scene.render.image_settings.quality)
        file_format, extension, settings = _without_loss(file_format)
    project, image_path, number = _reserve_next_image(out_dir, extension)
    try:
        saved = _snapshot(scene, settings)
        try:
            _configure(scene, camera, image_path, size, (file_format, settings), engine)
            _set_samples(scene, engine, samples, device)
            bpy.ops.render.render(write_still=True)
            masked = numbers if object_mask else {}
            files = _write_ground_truth(scene, image_path, masked, depth, normals)
        finally:
            _restore(scene, saved)

        full_boxes = _full_boxes(scene, camera, numbers, size) if boxes else None
        metadata_path = image_path.with_suffix(".json")
        run = {"format": file_format, "engine": engine, "samples": samples, "device": device}
        metadata = {
            "image": image_path.name,
            **run,
            **_scene_metadata(camera, size, files, (labels, numbers, full_boxes)),
            "depth_unit_mm": DEPTH_UNIT_MM if depth else None,
        }
        metadata_path.write_text(json.dumps(metadata, indent=2))
    except Exception:
        _delete_render_files(image_path)
        raise
    return {
        "image_path": str(image_path),
        "metadata_path": str(metadata_path),
        **{f"{key}_path": path and str(path) for key, path in files.items()},
        "number": number,
        "project": project,
        "format": file_format,
        "engine": engine,
        "resolution_px": list(size),
        "enlarge": enlarge,
    }


def _write_ground_truth(
    scene: Any, image_path: Path, numbers: dict[Any, int], depth: bool, normals: bool
) -> dict[str, Path | None]:
    return {
        # the server makes the label mask from the object mask
        "mask": None,
        "object_mask": _write_object_mask(scene, image_path, numbers),
        "depth": _write_depth(scene, image_path) if depth else None,
        "normals": _write_normals(scene, image_path) if normals else None,
    }


def _scene_metadata(
    camera: Any,
    size: tuple[int, int],
    files: dict[str, Path | None],
    labelled: tuple[dict[str, int], dict[Any, int], dict[Any, list[float] | None] | None],
) -> dict[str, Any]:
    labels, numbers, full_boxes = labelled
    return {
        "blender_version": bpy.app.version_string,
        "camera": _describe(camera, *size),
        "target": _target(camera),
        **{key: path and path.name for key, path in files.items()},
        "labels": labels,
        "objects": _labelled_objects(numbers, full_boxes),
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


def _labelled_objects(
    numbers: dict[Any, int], full_boxes: dict[Any, list[float] | None] | None
) -> list[dict[str, Any]]:
    return [
        {
            "id": number,
            "name": obj.name,
            "label": str(obj["label"]),
            "parent_id": numbers.get(_owner(obj.parent, numbers)),
            **({} if full_boxes is None else {"full_box_px": full_boxes[obj]}),
        }
        for obj, number in numbers.items()
    ]


def _full_boxes(
    scene: Any, camera: Any, numbers: dict[Any, int], size: tuple[int, int]
) -> dict[Any, list[float] | None]:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    projection = camera.calc_matrix_camera(depsgraph, x=size[0], y=size[1])
    view = projection @ camera.matrix_world.normalized().inverted()
    points: dict[Any, list[Any]] = {obj: [] for obj in numbers}
    for obj in scene.objects:
        owner = _owner(obj, numbers)
        if owner is not None and obj.type in SHAPES and not obj.hide_render:
            evaluated = obj.evaluated_get(depsgraph)
            matrix = view @ evaluated.matrix_world
            points[owner] += [matrix @ v.co.to_4d() for v in evaluated.to_mesh().vertices]
            evaluated.to_mesh_clear()
    return {obj: _pixel_box(corners, size) for obj, corners in points.items()}


def _pixel_box(points: list[Any], size: tuple[int, int]) -> list[float] | None:
    if not points or any(p.w <= 0 for p in points):
        return None
    xs = [(1 + p.x / p.w) / 2 * size[0] for p in points]
    ys = [(1 - p.y / p.w) / 2 * size[1] for p in points]
    return [round(value, 2) for value in (min(xs), min(ys), max(xs), max(ys))]


def _write_object_mask(scene: Any, image_path: Path, numbers: dict[Any, int]) -> Path | None:
    if not numbers:
        return None
    owners = {obj: _owner(obj, numbers) for obj in scene.objects}
    ids = {obj: numbers[owner] for obj, owner in owners.items() if owner}
    path = _beside(image_path, "objects")
    kept = {obj: obj.pass_index for obj in bpy.data.objects}
    try:
        with _exact_scene(scene) as (exact, tree, layers):
            exact.view_layers[0].use_pass_object_index = True
            divide = _maths(tree, "DIVIDE", layers.outputs["Object Index"], 65535)
            _connect_output(tree, divide.outputs[0])
            for obj in kept:
                obj.pass_index = ids.get(obj, 0)
            _render_png(exact, path, "BW", 16)
    finally:
        for obj, index in kept.items():
            obj.pass_index = index
    return path


def _write_depth(scene: Any, image_path: Path) -> Path:
    path = _beside(image_path, "depth")
    units = 1000 * scene.unit_settings.scale_length / DEPTH_UNIT_MM
    with _exact_scene(scene) as (exact, tree, layers):
        exact.view_layers[0].use_pass_z = True
        distance = _maths(tree, "MULTIPLY", layers.outputs["Depth"], units / 65535).outputs[0]
        in_range = _maths(tree, "LESS_THAN", distance, 1)
        known = _maths(tree, "MULTIPLY", distance, 0)
        tree.links.new(in_range.outputs[0], known.inputs[1])
        _connect_output(tree, known.outputs[0])
        _render_png(exact, path, "BW", 16)
    return path


def _write_normals(scene: Any, image_path: Path) -> Path:
    path = _beside(image_path, "normals")
    axes = scene.camera.matrix_world.normalized().col
    with _exact_scene(scene) as (exact, tree, layers):
        exact.view_layers[0].use_pass_normal = True
        turned = tree.nodes.new("ShaderNodeCombineXYZ")
        for index in range(3):
            along = tree.nodes.new("ShaderNodeVectorMath")
            along.operation = "DOT_PRODUCT"
            tree.links.new(layers.outputs["Normal"], along.inputs[0])
            along.inputs[1].default_value = axes[index][:3]
            tree.links.new(along.outputs["Value"], turned.inputs[index])
        colour = tree.nodes.new("ShaderNodeVectorMath")
        colour.operation = "MULTIPLY_ADD"
        tree.links.new(turned.outputs[0], colour.inputs[0])
        colour.inputs[1].default_value = colour.inputs[2].default_value = (0.5, 0.5, 0.5)
        _connect_output(tree, colour.outputs[0])
        _render_png(exact, path, "RGB", 8)
    return path


def _beside(image_path: Path, kind: str) -> Path:
    return image_path.with_name(f"{image_path.stem}_{kind}.png")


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


def _reserve_next_image(out_dir: str, extension: str) -> tuple[str, Path, int]:
    project = Path(bpy.data.filepath).stem or "untitled"
    folder = Path(out_dir) / project
    folder.mkdir(parents=True, exist_ok=True)
    used = (re.fullmatch(NUMBERED, p.stem) for p in folder.iterdir())
    number = max((int(match[1]) for match in used if match), default=0) + 1
    while True:
        try:
            # only one process can create the file, so the number is ours
            (folder / f"{number:04d}.json").open("x").close()
        except FileExistsError:
            number += 1
        else:
            return project, folder / f"{number:04d}{extension}", number


def _delete_render_files(image_path: Path) -> None:
    for path in image_path.parent.iterdir():
        match = re.fullmatch(NUMBERED, path.stem)
        if match and match[1] == image_path.stem:
            path.unlink(missing_ok=True)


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


def _image_size(scene: Any, camera: Any) -> tuple[int, int]:
    render = scene.render
    scene_size = (
        render.resolution_x * render.resolution_percentage // 100,
        render.resolution_y * render.resolution_percentage // 100,
    )
    width, height = camera.get("resolution_px", scene_size)
    return int(width), int(height)


def _rendered_size(
    camera: Any, size: tuple[int, int]
) -> tuple[tuple[int, int], dict[str, Any] | None]:
    frame = _frame(camera, size)
    scale = (frame.get("detail_width_px") or math.inf) / frame["resolution_px"][0]
    if scale >= 1:
        return size, None
    width, height = (max(MIN_SIDE, round(side * scale)) for side in size)
    return (width, height), {"size_px": list(size)}


def _without_loss(file_format: str) -> tuple[str, str, dict[str, Any]]:
    # the server enlarges it and then compresses it once; a jpeg has no transparency
    colours = {} if file_format == "PNG" else {"color_mode": "RGB"}
    return "PNG", ".png", {**colours, "color_depth": "8"}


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
        "mode": camera.get("mode"),
        "zoom": camera.get("zoom"),
        "digital_zoom": camera.get("digital_zoom"),
        "f_number": camera.get("f_number"),
        "focus_distance_mm": camera.get("focus_distance_mm"),
        "matrix_world": matrix,
        "location_mm": [matrix[row][3] for row in range(3)],
        "focal_length_mm": data.lens,
        "sensor_width_mm": data.sensor_width,
        "sensor_height_mm": data.sensor_height,
        "resolution_px": [width_px, height_px],
        "rendered_px": [width_px, height_px],
        "frame": _frame(camera, (width_px, height_px)),
        "intrinsics_px": {"fx": focal_px, "fy": focal_px, "cx": width_px / 2, "cy": height_px / 2},
    }


def _frame(obj: Any, size: tuple[int, int]) -> dict[str, Any]:
    width = obj.data.sensor_width
    stored = json.loads(obj.get("frame", "{}"))
    # a sensor changed by hand no longer is a crop of the stored frame
    if stored and math.isclose(stored.pop("view_width_mm"), width, rel_tol=1e-4):
        return stored
    full = {"sensor_width_mm": width, "resolution_px": list(size)}
    return {**full, "portrait": False, "crop": None, "detail_width_px": None}


def _target(camera: Any) -> dict[str, Any] | None:
    if "target_mm" not in camera:
        return None
    return {
        "name": camera.get("target_name"),
        "point_mm": list(camera["target_mm"]),
        "frame_offset_pct": list(camera["frame_offset_pct"]),
    }
