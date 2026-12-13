import shutil
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from tempfile import mkdtemp
from typing import Any, Literal

from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_call
from syren.dataset import (
    Layout,
    Rules,
    add_label_mask,
    add_render,
    add_visible_boxes,
    remove_object_mask,
)
from syren.formats import FORMATS, ImageFormat, format_settings

ENGINES = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE", "workbench": "BLENDER_WORKBENCH"}
MASKS = frozenset({"mask", "object_mask"})
BOXES = frozenset({"box", "full_box"})


@dataclass(frozen=True)
class RenderOptions:
    camera_name: str | None = None
    format: ImageFormat = ImageFormat.PNG
    quality: int | None = None
    engine: Literal["cycles", "eevee", "workbench"] = "cycles"
    samples: int = 64
    device: Literal["cpu", "gpu"] = "cpu"
    needs: frozenset[str] = MASKS


def render_image(
    client: BlenderClient, out_dir: Path, options: RenderOptions, timeout: float
) -> dict[str, Any]:
    needs, spec = options.needs, FORMATS[options.format]
    extra = {} if options.camera_name is None else {"camera_name": options.camera_name}
    code = build_call(
        "syren.blender_side.render",
        "render_image",
        out_dir=str(out_dir),
        file_format=spec.blender_format,
        extension=spec.extension,
        settings=format_settings(options.format, {"quality": options.quality}),
        engine=ENGINES[options.engine],
        samples=options.samples,
        device=options.device.upper(),
        object_mask=bool(needs & (MASKS | {"objects", "box"})),
        depth="depth" in needs,
        normals="normals" in needs,
        boxes="full_box" in needs,
        **extra,
    )
    info = client.execute(code, timeout=timeout).result
    for key in ("image_path", "object_mask_path", "depth_path", "normals_path"):
        if info.get(key) is not None:
            _check_written(Path(info[key]))
    if info.get("object_mask_path") is not None:
        _use_object_mask(info, needs)
    return info


def _use_object_mask(info: dict[str, Any], needs: frozenset[str]) -> None:
    metadata = Path(info["metadata_path"])
    if "mask" in needs:
        info["mask_path"] = str(add_label_mask(metadata))
    if "box" in needs:
        add_visible_boxes(metadata)
        # the boxes now tell what is visible
        if "object_mask" not in needs:
            remove_object_mask(metadata)
            info["object_mask_path"] = None


def _check_written(image: Path) -> None:
    if not image.is_file() or image.stat().st_size == 0:
        raise ValueError(f"blender reported {image} but it is missing or empty")


def add_image(
    metadata: Path, target: Path, save: Layout, rules: Rules | None = None, split: str | None = None
) -> dict[str, Any]:
    added = add_render(metadata, target, save, rules, split)
    return {
        "project": added.project,
        "dataset": added.dataset,
        "dataset_path": str(target),
        "number": added.number,
        "name": added.name,
        "labels": None if added.labels is None else list(added.labels),
    }


def render_into_dataset(
    client: BlenderClient,
    out_dir: Path,
    dataset: str,
    save: Layout,
    options: RenderOptions,
    timeout: float,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    staging = Path(mkdtemp(prefix="staging-", dir=out_dir))
    try:
        info = render_image(client, staging, options, timeout)
    except Exception:
        # blender may still be writing after a timeout, so only an unused folder goes
        with suppress(OSError):
            staging.rmdir()
        raise
    try:
        added = add_image(Path(info["metadata_path"]), out_dir / info["project"] / dataset, save)
    except Exception as exc:
        raise ValueError(f"{exc}\nthe render was kept in {staging}") from exc
    shutil.rmtree(staging, ignore_errors=True)
    return added | {key: info[key] for key in ("format", "engine", "resolution_px")}
