import shutil
from contextlib import suppress
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import mkdtemp
from typing import Any, Literal

from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_call
from syren.config import Settings
from syren.dataset.dataset import (
    Layout,
    add_label_mask,
    add_render,
    add_visible_boxes,
    enlarge,
    remove_object_mask,
    renders_for,
)
from syren.dataset.layout_library import layout_for
from syren.dataset.state import Rules, check_split
from syren.formats import FORMATS, ImageFormat, format_settings
from syren.projects import check_name

ENGINES = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE", "workbench": "BLENDER_WORKBENCH"}
MASKS = frozenset({"mask", "object_mask"})
BOXES = frozenset({"box", "full_box"})
NEED_LABELS = MASKS | BOXES | {"objects"}


@dataclass(frozen=True)
class RenderOptions:
    camera_name: str | None = None
    format: ImageFormat = ImageFormat.PNG
    quality: int | None = None
    engine: Literal["cycles", "eevee", "workbench"] = "cycles"
    samples: int = 64
    device: Literal["cpu", "gpu"] = "cpu"
    needs: frozenset[str] = MASKS


@dataclass(frozen=True)
class Switches:
    format: ImageFormat | None = None
    quality: int | None = None
    masks: bool = True
    depth: bool = False
    normals: bool = False
    boxes: bool = False

    @property
    def needs(self) -> frozenset[str]:
        return frozenset(
            {
                *(MASKS if self.masks else ()),
                *(BOXES if self.boxes else ()),
                *(("depth",) if self.depth else ()),
                *(("normals",) if self.normals else ()),
            }
        )

    def refuse_with(self, dataset: "OpenDataset") -> None:
        given = {
            "format": self.format is not None,
            "quality": self.quality is not None,
            "masks": not self.masks,
            "depth": self.depth,
            "normals": self.normals,
            "boxes": self.boxes,
        }
        if dataset.rules.layout is not None and any(given.values()):
            raise ValueError(
                f"the layout {dataset.rules.layout.name} decides what is rendered and saved, "
                f"so leave out {', '.join(key for key, used in given.items() if used)}"
            )


def render_image(
    client: BlenderClient, out_dir: Path, options: RenderOptions, timeout: float
) -> dict[str, Any]:
    spec, rendered = FORMATS[options.format], renders_for(options.needs)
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
        object_mask="object_mask" in rendered,
        depth="depth" in rendered,
        normals="normals" in rendered,
        boxes="full_box" in options.needs,
        **extra,
    )
    info = client.execute(code, timeout=timeout).result
    for key in ("image_path", "object_mask_path", "depth_path", "normals_path"):
        if info.get(key) is not None:
            _check_written(Path(info[key]))
    larger = info.pop("enlarge", None)
    if larger is not None:
        width, height = larger["size_px"]
        quality = options.quality or larger["quality"]
        image = enlarge(Path(info["metadata_path"]), (width, height), spec, quality)
        info |= {
            "image_path": str(image),
            "format": spec.blender_format,
            "resolution_px": [width, height],
        }
    if info.get("object_mask_path") is not None:
        _use_object_mask(info, options.needs)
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
    rules = rules or Rules()
    added = add_render(metadata, target, save, rules, split)
    result: dict[str, Any] = {
        "project": added.project,
        "dataset": added.dataset,
        "dataset_path": str(target),
        "number": added.number,
        "name": added.name,
        "labels": None if added.labels is None else list(added.labels),
    }
    if rules.layout is not None:
        result["layout"] = rules.layout.name
    if added.split is not None:
        result["split"] = added.split
    if added.labels is None and rules.needs & NEED_LABELS:
        result["warning"] = (
            "no object in the scene has a label, so this image was added as one without objects"
        )
    return result


@dataclass(frozen=True)
class OpenDataset:
    target: Path
    save: Layout
    rules: Rules


def open_dataset(
    client: BlenderClient,
    settings: Settings,
    name: str,
    layout: str | None = None,
    split: str | None = None,
) -> OpenDataset:
    check_name("dataset", name)
    opened = client.execute(build_call("syren.blender_side.project", "current_project")).result
    target = settings.out_dir / (opened["name"] or "untitled") / name
    save, rules = layout_for(target, layout, settings)
    check_split(rules, split)
    return OpenDataset(target, save, rules)


def _add_rendered(info: dict[str, Any], dataset: OpenDataset, split: str | None) -> dict[str, Any]:
    project = dataset.target.parent.name
    if info["project"] != project:
        raise ValueError(f"the open project changed from {project} to {info['project']}")
    metadata = Path(info["metadata_path"])
    return add_image(metadata, dataset.target, dataset.save, dataset.rules, split)


def render_into_dataset(
    client: BlenderClient,
    dataset: OpenDataset,
    options: RenderOptions,
    timeout: float,
    split: str | None = None,
) -> dict[str, Any]:
    out_dir = dataset.target.parent.parent
    kept = ["engine", "resolution_px"]
    if dataset.rules.layout is None:
        kept.append("format")
    else:
        # the layout converts to its own format
        options = replace(options, format=ImageFormat.PNG, quality=None, needs=dataset.rules.needs)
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
        added = _add_rendered(info, dataset, split)
    except Exception as exc:
        raise ValueError(f"{exc}\nthe render was kept in {staging}") from exc
    shutil.rmtree(staging, ignore_errors=True)
    return added | {key: info[key] for key in kept}
