import json
import runpy
import shutil
import sys
import traceback
from collections.abc import Callable
from contextlib import redirect_stdout
from dataclasses import dataclass
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from PIL import Image
from pydantic import BaseModel

from syren.dataset.index import PlainRender, plain_renders, read_plain, visible
from syren.dataset.layouts import DATA_SUFFIXES
from syren.dataset.regions import visible_boxes
from syren.dataset.samples import write_samples
from syren.dataset.state import Rules, locked, register_next_image, state_path, write_json
from syren.formats import FormatSpec
from syren.projects import check_name

VISIBLE = ("objects", "box")
EXACT_FILES = ("object_mask", "depth", "normals")


class LayoutError(ValueError):
    pass


class Render(BaseModel):
    project: str
    dataset: str
    number: int
    name: str
    image: Path
    mask: Path | None
    object_mask: Path | None
    labels: dict[str, int] | None
    objects: list[dict[str, Any]] | None
    camera: dict[str, Any]
    target: dict[str, Any] | None
    all_labels: dict[str, int]
    depth: Path | None = None
    depth_unit_mm: float | None = None
    normals: Path | None = None
    split: str | None = None


Layout = Callable[[Render, Path], object]


def default_layout(render: Render, out: Path) -> None:
    row: dict[str, Any] = {}
    for key, folder, source in (
        ("file_name", "images", render.image),
        ("mask_file_name", "masks", render.mask),
        ("object_mask_file_name", "object_masks", render.object_mask),
        ("depth_file_name", "depth", render.depth),
        ("normals_file_name", "normals", render.normals),
    ):
        row[key] = None
        if source is not None:
            row[key] = f"{folder}/{render.name}{source.suffix}"
            (out / folder).mkdir(exist_ok=True)
            shutil.copyfile(source, out / row[key])
    row["labels"] = None if render.labels is None else list(render.labels)
    row |= render.model_dump(mode="json", include={"objects", "camera", "target", "depth_unit_mm"})
    write_json(out / "labels.json", render.all_labels)
    with (out / "metadata.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_layout_script(script: Path | None) -> Layout:
    if script is None:
        return default_layout
    try:
        with redirect_stdout(sys.stderr):
            save = runpy.run_path(str(script)).get("save")
    except (Exception, SystemExit) as exc:
        raise LayoutError(f"cannot load the layout {script}:\n{traceback.format_exc()}") from exc
    if not callable(save):
        raise LayoutError(f"the layout {script} has no function called save")
    return save


def add_render(
    metadata: Path, target: Path, save: Layout, rules: Rules | None = None, split: str | None = None
) -> Render:
    rules = rules or Rules()
    with locked(target):
        render = _add(metadata, target, save, rules, split)
        rules.finish()
    return render


def _add(metadata: Path, target: Path, save: Layout, rules: Rules, split: str | None) -> Render:
    plain = read_plain(metadata)
    labels, objects = visible(metadata, plain)
    project, dataset = target.parent.name, target.name
    state, split = register_next_image(target, plain.labels, rules, split)
    number = state.next_number - 1
    with TemporaryDirectory(ignore_cleanup_errors=True) as work:
        render = Render(
            project=project,
            dataset=dataset,
            number=number,
            name=rules.name(project, dataset, number, split),
            image=metadata.with_name(plain.image),
            mask=_remapped_mask(metadata, plain, state.labels, Path(work)),
            object_mask=metadata.with_name(plain.object_mask) if plain.object_mask else None,
            labels=None if labels is None else {label: state.labels[label] for label in labels},
            objects=objects,
            camera=plain.camera,
            target=plain.target,
            all_labels=state.labels,
            depth=metadata.with_name(plain.depth) if plain.depth else None,
            depth_unit_mm=plain.depth_unit_mm,
            normals=metadata.with_name(plain.normals) if plain.normals else None,
            split=split,
        )
        try:
            # stdout carries the mcp protocol
            with redirect_stdout(sys.stderr):
                save(render, target)
        except LayoutError:
            raise
        except (Exception, SystemExit) as exc:
            raise LayoutError(f"the layout failed:\n{traceback.format_exc()}") from exc
    return render


def export(
    folder: Path, name: str, save: Layout, rules: Rules | None = None
) -> tuple[Path, int, list[str]]:
    rules = rules or Rules()
    check_name("dataset", name)
    renders, skipped = plain_renders(folder)
    _check_complete(renders, rules.needs)
    names = (name if number == 0 else f"{name}_{number}" for number in count())
    target = next(path for path in (folder / name for name in names) if not path.exists())
    with locked(target):
        target.mkdir()
        try:
            for path, _ in renders:
                _add(path, target, save, rules, None)
            rules.finish()
        except BaseException:
            shutil.rmtree(target)
            state_path(target).unlink(missing_ok=True)
            raise
    return target, len(renders), skipped


def renders_for(needs: frozenset[str]) -> list[str]:
    masked = not needs.isdisjoint({"mask", "object_mask", *VISIBLE})
    return [
        "image",
        *(["object_mask"] if masked else []),
        *(kind for kind in ("depth", "normals") if kind in needs),
    ]


def _check_complete(renders: list[tuple[Path, PlainRender]], needs: frozenset[str]) -> None:
    lacking = [(path.name, _lacks(plain, needs)) for path, plain in renders]
    if any(words for _, words in lacking):
        named = ", ".join(f"{name} ({' and '.join(words)})" for name, words in lacking if words)
        raise ValueError(f"render these again with what the layout uses: {named}")


def _lacks(plain: PlainRender, needs: frozenset[str]) -> list[str]:
    masked = plain.mask is not None and plain.object_mask is not None
    boxed = all("box_px" in entry for entry in plain.objects)
    uses_masks = needs & ({"mask", "object_mask"} if boxed else {"mask", "object_mask", *VISIBLE})
    full = all("full_box_px" in entry for entry in plain.objects)
    checks = (
        ("masks", uses_masks and plain.objects and not masked),
        ("full boxes", "full_box" in needs and not full),
        ("depth", "depth" in needs and plain.depth is None),
        ("normals", "normals" in needs and plain.normals is None),
    )
    return [word for word, lacks in checks if lacks]


@dataclass(frozen=True)
class Trial:
    sample: Render
    files: list[str]
    contents: dict[str, str]
    unsaved: list[str]


def try_layout(save: Layout, rules: Rules | None = None) -> Trial:
    with TemporaryDirectory(ignore_cleanup_errors=True) as work:
        folder = Path(work) / "sample"
        target = folder / "sample_dataset"
        samples = [add_render(path, target, save, rules) for path in write_samples(folder)]
        files = sorted(path for path in target.rglob("*") if path.is_file())
        saved = {path.read_bytes() for path in files}
        return Trial(
            sample=samples[0],
            files=[path.relative_to(target).as_posix() for path in files],
            contents={
                path.relative_to(target).as_posix(): path.read_text("utf-8", errors="replace")
                for path in files
                if path.suffix in DATA_SUFFIXES
            },
            unsaved=[s.name for s in samples if s.image.read_bytes() not in saved],
        )


def _remapped_mask(
    metadata: Path, plain: PlainRender, ids: dict[str, int], work: Path
) -> Path | None:
    if plain.mask is None:
        return None
    table = bytearray(256)
    for label, number in plain.labels.items():
        table[number] = ids[label]
    path = work / plain.mask
    with Image.open(metadata.with_name(plain.mask)) as image:
        pixels = image.tobytes().translate(table)
        Image.frombytes("L", image.size, pixels).save(path)
    return path


def enlarge(metadata: Path, size: tuple[int, int], spec: FormatSpec, quality: int) -> Path:
    render = json.loads(metadata.read_bytes())
    rendered = metadata.with_name(render["image"])
    image = rendered.with_suffix(spec.extension)
    _resize(rendered, image, size, Image.Resampling.BICUBIC, quality)
    if image != rendered:
        rendered.unlink()
    for path in (metadata.with_name(render[k]) for k in EXACT_FILES if render.get(k)):
        # a blend of two ids or two distances is a wrong value
        _resize(path, path, size, Image.Resampling.NEAREST)
    camera = render["camera"]
    across, down = (new / old for new, old in zip(size, camera["resolution_px"], strict=True))
    sides = {"fx": across, "fy": down, "cx": across, "cy": down}
    camera["resolution_px"] = list(size)
    camera["intrinsics_px"] = {k: v * sides[k] for k, v in camera["intrinsics_px"].items()}
    for entry in render["objects"]:
        if entry.get("full_box_px"):
            scaled = zip(entry["full_box_px"], (across, down) * 2, strict=True)
            entry["full_box_px"] = [round(value * scale, 2) for value, scale in scaled]
    write_json(metadata, render | {"image": image.name, "format": spec.blender_format})
    return image


def _resize(
    source: Path, target: Path, size: tuple[int, int], how: Image.Resampling, quality: int = 100
) -> None:
    with Image.open(source) as image:
        opened: Any = image
        resized = opened.resize(size, how)
    resized.save(target, quality=quality)


def add_label_mask(metadata: Path) -> Path | None:
    render = json.loads(metadata.read_bytes())
    if render["object_mask"] is None:
        return None
    table = [0] * 65536
    for entry in render["objects"]:
        table[entry["id"]] = render["labels"][entry["label"]]
    path = metadata.with_name(f"{metadata.stem}_mask.png")
    with Image.open(metadata.with_name(render["object_mask"])) as image:
        ids: Any = image.convert("I")
        ids.point(table, "L").save(path)
    render["mask"] = path.name
    write_json(metadata, render)
    return path


def remove_object_mask(metadata: Path) -> None:
    render = json.loads(metadata.read_bytes())
    write_json(metadata, render | {"object_mask": None})
    metadata.with_name(render["object_mask"]).unlink()


def add_visible_boxes(metadata: Path) -> None:
    render = json.loads(metadata.read_bytes())
    if render["object_mask"] is None:
        return
    boxes = visible_boxes(metadata.with_name(render["object_mask"]))
    for entry in render["objects"]:
        entry["box_px"] = boxes.get(entry["id"])
    write_json(metadata, render)
