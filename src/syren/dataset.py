import json
import re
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
from pydantic import BaseModel, ConfigDict

from syren.projects import check_name

MAX_LABELS = 255
SAMPLE_CAMERA: dict[str, Any] = {
    "name": "phone",
    "profile": None,
    "lens": None,
    "f_number": None,
    "focus_distance_mm": None,
    "matrix_world": [[1, 0, 0, 0], [0, 0, -1, -3000], [0, 1, 0, 1000], [0, 0, 0, 1]],
    "location_mm": [0, -3000, 1000],
    "focal_length_mm": 6.9,
    "sensor_width_mm": 9.6,
    "sensor_height_mm": 3.2,
    "resolution_px": [3, 1],
    "intrinsics_px": {"fx": 2.15625, "fy": 2.15625, "cx": 1.5, "cy": 0.5},
}
SAMPLE_TARGET = {"name": "table 1", "point_mm": [0, 0, 1000], "frame_offset_pct": [0, 0]}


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


Layout = Callable[[Render, Path], object]


class State(BaseModel):
    next_number: int = 1
    labels: dict[str, int] = {}


class PlainRender(BaseModel):
    model_config = ConfigDict(extra="allow")

    image: str
    mask: str | None = None
    object_mask: str | None = None
    labels: dict[str, int] = {}
    objects: list[dict[str, Any]] = []
    camera: dict[str, Any]
    target: dict[str, Any] | None = None
    depth: str | None = None
    depth_unit_mm: float | None = None
    normals: str | None = None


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
    _write_json(out / "labels.json", render.all_labels)
    with (out / "metadata.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_layout(script: Path | None) -> Layout:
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


def add_render(metadata: Path, target: Path, save: Layout) -> Render:
    plain = _read_plain(metadata)
    labels, objects = _visible(metadata, plain)
    project, dataset = target.parent.name, target.name
    state = _take_number(target, plain.labels)
    number = state.next_number - 1
    prefix = dataset if f"{dataset}_".startswith(f"{project}_") else f"{project}_{dataset}"
    with TemporaryDirectory(ignore_cleanup_errors=True) as work:
        render = Render(
            project=project,
            dataset=dataset,
            number=number,
            name=f"{prefix}_img_{number}",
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
        )
        try:
            # stdout carries the mcp protocol
            with redirect_stdout(sys.stderr):
                save(render, target)
        except (Exception, SystemExit) as exc:
            raise LayoutError(f"the layout failed:\n{traceback.format_exc()}") from exc
    return render


def export(folder: Path, name: str, save: Layout) -> tuple[Path, int, list[str]]:
    check_name("dataset", name)
    renders, skipped = _plain_renders(folder)
    names = (name if number == 0 else f"{name}_{number}" for number in count())
    target = next(path for path in (folder / name for name in names) if not path.exists())
    target.mkdir()
    try:
        for path, _ in renders:
            add_render(path, target, save)
    except BaseException:
        shutil.rmtree(target)
        _state_path(target).unlink(missing_ok=True)
        raise
    return target, len(renders), skipped


@dataclass(frozen=True)
class Trial:
    sample: Render
    files: list[str]
    unsaved: list[str]


def try_layout(save: Layout) -> Trial:
    with TemporaryDirectory(ignore_cleanup_errors=True) as work:
        folder = Path(work) / "sample"
        target = folder / "sample_dataset"
        samples = [add_render(path, target, save) for path in _write_samples(folder)]
        files = sorted(path for path in target.rglob("*") if path.is_file())
        saved = {path.read_bytes() for path in files}
        return Trial(
            sample=samples[0],
            files=[path.relative_to(target).as_posix() for path in files],
            unsaved=[s.name for s in samples if s.image.read_bytes() not in saved],
        )


def _write_samples(folder: Path) -> list[Path]:
    folder.mkdir()
    size = (3, 1)
    paths: list[Path] = []
    # the second adds a label and the third has no masks, the two cases scripts tend to miss
    for number, labels in enumerate((["chair", "table"], ["chair", "lamp"], []), 1):
        stem = f"{number:04d}"
        Image.new("RGB", size, (80 * number, 120, 160)).save(folder / f"{stem}.png")
        render: dict[str, Any] = {
            "image": f"{stem}.png",
            "camera": SAMPLE_CAMERA,
            "target": SAMPLE_TARGET,
        }
        if labels:
            render |= {
                "mask": f"{stem}_mask.png",
                "object_mask": f"{stem}_objects.png",
                "labels": {label: i for i, label in enumerate(labels, 1)},
                "objects": [
                    {
                        "id": i,
                        "name": f"{label} 1",
                        "label": label,
                        "parent_id": None,
                        "full_box_px": [i, 0, i + 1, 1],
                        "box_px": [i, 0, i + 1, 1],
                    }
                    for i, label in enumerate(labels, 1)
                ],
            }
            Image.frombytes("L", size, bytes([0, 1, 2])).save(folder / f"{stem}_mask.png")
            wide = bytes([0, 0, 1, 0, 2, 0])
            Image.frombytes("I;16", size, wide).save(folder / f"{stem}_objects.png")
        if number == 1:
            render |= {
                "depth": f"{stem}_depth.png",
                "depth_unit_mm": 0.5,
                "normals": f"{stem}_normals.png",
            }
            Image.new("I;16", size, 6000).save(folder / render["depth"])
            Image.new("RGB", size, (128, 128, 255)).save(folder / render["normals"])
        paths.append(folder / f"{stem}.json")
        _write_json(paths[-1], render)
    return paths


def _state_path(target: Path) -> Path:
    return target.with_name(f"{target.name}.state.json")


def _take_number(target: Path, labels: dict[str, int]) -> State:
    path = _state_path(target)
    state = State()
    if target.is_dir() and path.is_file():
        state = State.model_validate_json(path.read_bytes())
    for label in labels:
        state.labels.setdefault(label, len(state.labels) + 1)
    if len(state.labels) > MAX_LABELS:
        raise ValueError(f"a dataset holds at most {MAX_LABELS} labels")
    state.next_number += 1
    target.mkdir(parents=True, exist_ok=True)
    _write_json(path, state.model_dump())
    return state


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


def build_index(folder: Path) -> tuple[Path, list[str]]:
    renders, skipped = _plain_renders(folder)
    entries: list[dict[str, Any]] = []
    for path, plain in renders:
        labels, objects = _visible(path, plain)
        entries.append(
            {
                **plain.model_dump(mode="json"),
                "visible_labels": labels,
                "visible_objects": None if objects is None else [o["name"] for o in objects],
            }
        )
    index = {
        "project": folder.name,
        "labels": sorted({label for _, plain in renders for label in plain.labels}),
        "renders": entries,
    }
    path = folder / "index.json"
    _write_json(path, index)
    return path, skipped


def _plain_renders(folder: Path) -> tuple[list[tuple[Path, PlainRender]], list[str]]:
    numbered = [path for path in folder.glob("*.json") if re.fullmatch(r"\d{4,}", path.stem)]
    found = [(path, _read_plain(path)) for path in sorted(numbered, key=lambda p: int(p.stem))]
    renders = [(path, plain) for path, plain in found if (folder / plain.image).is_file()]
    if not renders:
        raise ValueError(f"no renders in {folder}")
    return renders, [path.name for path, plain in found if not (folder / plain.image).is_file()]


def _read_plain(path: Path) -> PlainRender:
    try:
        return PlainRender.model_validate_json(path.read_bytes())
    except ValueError as exc:
        raise ValueError(f"{path} is not the json of a render: {exc}") from exc


def _visible(
    path: Path, plain: PlainRender
) -> tuple[list[str] | None, list[dict[str, Any]] | None]:
    labels, objects = None, _visible_objects(path, plain)
    if plain.mask is not None:
        ids = _ids(path.with_name(plain.mask))
        labels = [label for label, number in plain.labels.items() if number in ids]
    elif objects is not None:
        seen = {entry["label"] for entry in objects}
        labels = [label for label in plain.labels if label in seen]
    return labels, objects


def _visible_objects(path: Path, plain: PlainRender) -> list[dict[str, Any]] | None:
    if plain.object_mask is not None:
        ids = _ids(path.with_name(plain.object_mask))
        return [entry for entry in plain.objects if entry["id"] in ids]
    if plain.objects and all("box_px" in entry for entry in plain.objects):
        return [entry for entry in plain.objects if entry["box_px"] is not None]
    return None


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
    _write_json(metadata, render)
    return path


def remove_object_mask(metadata: Path) -> None:
    render = json.loads(metadata.read_bytes())
    _write_json(metadata, render | {"object_mask": None})
    metadata.with_name(render["object_mask"]).unlink()


def add_visible_boxes(metadata: Path) -> None:
    render = json.loads(metadata.read_bytes())
    if render["object_mask"] is None:
        return
    with Image.open(metadata.with_name(render["object_mask"])) as image:
        rows = _spans(image)
        columns = _spans(image.transpose(Image.Transpose.TRANSPOSE))
    for entry in render["objects"]:
        entry["box_px"] = None
        if entry["id"] in rows:
            (left, right), (top, bottom) = columns[entry["id"]], rows[entry["id"]]
            entry["box_px"] = [left, top, right, bottom]
    _write_json(metadata, render)


def _spans(image: Image.Image) -> dict[int, tuple[int, int]]:
    pixels = memoryview(image.tobytes()).cast("H")
    spans: dict[int, tuple[int, int]] = {}
    for row in range(image.height):
        for number in set(pixels[row * image.width : (row + 1) * image.width]):
            spans[number] = spans.get(number, (row, row))[0], row + 1
    return spans


def _ids(path: Path) -> set[int]:
    with Image.open(path) as image:
        return set(memoryview(image.tobytes()).cast("B" if image.mode == "L" else "H"))


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
