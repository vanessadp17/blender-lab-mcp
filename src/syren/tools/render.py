import shutil
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from tempfile import mkdtemp
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_call
from syren.config import Settings
from syren.dataset import (
    Layout,
    add_label_mask,
    add_render,
    add_visible_boxes,
    load_layout,
    remove_object_mask,
)
from syren.formats import FORMATS, ImageFormat, format_settings
from syren.projects import check_name
from syren.tools import Px

INSTRUCTIONS = """\
render_camera renders through a camera and saves the image under out/<project>/ as a numbered
file with a json of the camera pose, optics and aim beside it. Pick the image format, the engine
and the device; cycles on the cpu is the default. When objects have labels it also saves two masks,
NNNN_mask.png with the label of each pixel and NNNN_objects.png with the object, and the json maps
their ids to names. Pass masks=False to leave them out, such as while you check framing and light.

To build a training dataset, label the objects first, then pass the same dataset name to every
render_camera call that belongs in it. Leave dataset out while you check framing and light, so
test renders stay out of it.

depth, normals and boxes add more ground truth to a render: the distance of each pixel, the
direction of each surface, and where each labelled object is in the image. Ask for them when the
user wants them, and then for every image of that dataset."""

ENGINES = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE", "workbench": "BLENDER_WORKBENCH"}


def _check_written(image: Path) -> None:
    if not image.is_file() or image.stat().st_size == 0:
        raise ValueError(f"blender reported {image} but it is missing or empty")


def _render_into_dataset(
    render: Callable[[Path], dict[str, Any]], out_dir: Path, dataset: str, save: Layout
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    staging = Path(mkdtemp(prefix="staging-", dir=out_dir))
    try:
        info = render(staging)
    except Exception:
        # blender may still be writing after a timeout, so only an unused folder goes
        with suppress(OSError):
            staging.rmdir()
        raise
    target = out_dir / info["project"] / dataset
    try:
        added = add_render(Path(info["metadata_path"]), target, save)
    except Exception as exc:
        raise ValueError(f"{exc}\nthe render was kept in {staging}") from exc
    shutil.rmtree(staging, ignore_errors=True)
    return {
        "project": added.project,
        "dataset": added.dataset,
        "dataset_path": str(target),
        "number": added.number,
        "name": added.name,
        "labels": None if added.labels is None else list(added.labels),
        **{key: info[key] for key in ("format", "engine", "resolution_px")},
    }


def register(server: FastMCP, client: BlenderClient, settings: Settings) -> None:
    @server.tool()
    def render_camera(
        camera_name: str | None = None,
        format: ImageFormat = ImageFormat.PNG,
        engine: Literal["cycles", "eevee", "workbench"] = "cycles",
        samples: Px = 64,
        device: Literal["cpu", "gpu"] = "cpu",
        quality: int | None = None,
        dataset: str | None = None,
        masks: bool = True,
        depth: bool = False,
        normals: bool = False,
        boxes: bool = False,
    ) -> dict[str, Any]:
        """Render through a camera and save the image with its metadata under out/<project>/.

        Renders the scene camera unless camera_name is given. The image is numbered 0001, 0002 and
        so on, with a json of the same number holding the camera pose in millimetres, its optics,
        pixel intrinsics and the aim. quality (1 to 100) applies to jpeg only. samples applies to
        cycles and eevee, and device to cycles. Blender must run on this machine.

        When the scene has labelled objects, two masks of the same size are saved beside the image:
        mask_path is 8-bit grey with the label id of each pixel, object_mask_path is 16-bit grey
        with the object id, and 0 is background in both. The json holds labels as {label: id} and
        objects with their id, name, label and parent_id. Both paths are null without labels
        or with masks=False, and masks cannot be added later without rendering again.

        depth saves depth_path, 16-bit grey: the pixel value times depth_unit_mm in the json is
        the distance along the viewing direction, and 0 is no surface or farther than 32.77 m.
        normals saves normals_path, 8-bit colour: red is right, green is up and blue is towards
        the camera, stored as (n + 1) / 2. boxes adds two boxes to each labelled object in the
        json as [left, top, right, bottom] in pixels: box_px around the pixels you can see, null
        when there are none, and full_box_px around the whole object, also where it is hidden or
        outside the image. depth and normals work without labels and add one quick render each. The
        masks share one, which boxes need too: with masks=False they still cost it, but no mask
        is kept.

        With dataset, the image is added to out/<project>/<dataset>/ instead and no numbered files
        are written. The user's layout script decides the files there. Without one the image is
        images/<name>.png or .jpg under dataset_path, with its masks in masks/ and object_masks/,
        depth/ and normals/ if asked for, and a row in metadata.jsonl. labels lists what is
        visible, or is null without labels or when both masks and boxes are off.
        """
        options = format_settings(format, {"quality": quality})
        spec = FORMATS[format]
        extra = {} if camera_name is None else {"camera_name": camera_name}

        def render(out_dir: Path) -> dict[str, Any]:
            code = build_call(
                "syren.blender_side.render",
                "render_image",
                out_dir=str(out_dir),
                file_format=spec.blender_format,
                extension=spec.extension,
                settings=options,
                engine=ENGINES[engine],
                samples=samples,
                device=device.upper(),
                object_mask=masks or boxes,
                depth=depth,
                normals=normals,
                boxes=boxes,
                **extra,
            )
            info = client.execute(code, timeout=settings.render_timeout).result
            for key in ("image_path", "object_mask_path", "depth_path", "normals_path"):
                if info.get(key) is not None:
                    _check_written(Path(info[key]))
            metadata = Path(info["metadata_path"])
            has_mask = info.get("object_mask_path") is not None
            if has_mask and masks:
                info["mask_path"] = str(add_label_mask(metadata))
            if boxes:
                add_visible_boxes(metadata)
            if has_mask and not masks:
                remove_object_mask(metadata)
                info["object_mask_path"] = None
            return info

        if dataset is None:
            return render(settings.out_dir)
        check_name("dataset", dataset)
        save = load_layout(settings.layout_script)
        return _render_into_dataset(render, settings.out_dir, dataset, save)
