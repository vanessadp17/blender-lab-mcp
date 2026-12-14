import json
import re
import runpy
import shutil
import sys
import traceback
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager, redirect_stdout, suppress
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from filelock import FileLock, Timeout
from PIL import Image
from pydantic import BaseModel, ConfigDict

from syren.dataset.layouts import DATA_SUFFIXES
from syren.dataset.regions import visible_boxes
from syren.formats import FormatSpec
from syren.projects import check_name

MAX_LABELS = 255
LOCK_WAIT_S = 60
VISIBLE = ("objects", "box")
EXACT_FILES = ("object_mask", "depth", "normals")
SAMPLE_CAMERA: dict[str, Any] = {
    "name": "phone",
    "profile": None,
    "lens": None,
    "mode": None,
    "zoom": None,
    "digital_zoom": None,
    "f_number": None,
    "focus_distance_mm": None,
    "matrix_world": [[1, 0, 0, 0], [0, 0, -1, -3000], [0, 1, 0, 1000], [0, 0, 0, 1]],
    "location_mm": [0, -3000, 1000],
    "focal_length_mm": 6.9,
    "sensor_width_mm": 9.6,
    "sensor_height_mm": 3.2,
    "resolution_px": [3, 1],
    "rendered_px": [3, 1],
    "frame": {
        "sensor_width_mm": 9.6,
        "resolution_px": [3, 1],
        "portrait": False,
        "crop": None,
        "detail_width_px": None,
    },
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
    split: str | None = None


Layout = Callable[[Render, Path], object]


class StoredLayout(BaseModel):
    name: str
    layout: dict[str, Any]


class State(BaseModel):
    next_number: int = 1
    labels: dict[str, int] = {}
    layout: StoredLayout | None = None
    splits: dict[str, int] = {}


def _default_name(project: str, dataset: str, number: int, _split: str | None) -> str:
    prefix = dataset if f"{dataset}_".startswith(f"{project}_") else f"{project}_{dataset}"
    return f"{prefix}_img_{number}"


@dataclass(frozen=True)
class Rules:
    name: Callable[[str, str, int, str | None], str] = _default_name
    splits: Mapping[str, float] = field(default_factory=dict[str, float])
    needs: frozenset[str] = frozenset()
    layout: StoredLayout | None = None
    finish: Callable[[], None] = lambda: None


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
    plain = _read_plain(metadata)
    labels, objects = _visible(metadata, plain)
    project, dataset = target.parent.name, target.name
    state, split = _register_next_image(target, plain.labels, rules, split)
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
    renders, skipped = _plain_renders(folder)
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
            _state_path(target).unlink(missing_ok=True)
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
        samples = [add_render(path, target, save, rules) for path in _write_samples(folder)]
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


@contextmanager
def locked(target: Path) -> Generator[None]:
    path = target.with_name(f".{target.name}.lock")
    lock = FileLock(path)
    try:
        lock.acquire(timeout=LOCK_WAIT_S)
    except Timeout as exc:
        raise ValueError(
            f"the dataset {target.name} is in use by another syren process; try again later"
        ) from exc
    try:
        yield
    finally:
        # only safe while the lock is held; on windows filelock deletes it after the release
        with suppress(PermissionError):
            path.unlink(missing_ok=True)
        lock.release()


def _state_path(target: Path) -> Path:
    return target.with_name(f"{target.name}.state.json")


def load_state(target: Path) -> State | None:
    if not target.is_dir():
        return None
    with locked(target):
        return _read_state(target)


def _read_state(target: Path) -> State | None:
    path = _state_path(target)
    if target.is_dir() and path.is_file():
        return State.model_validate_json(path.read_bytes())
    return None


def check_split(rules: Rules, split: str | None) -> None:
    if split is not None and split not in rules.splits:
        raise ValueError(f"unknown split {split!r}; {', '.join(rules.splits) or 'no splits here'}")


def choose_split(target: Path, rules: Rules, images: int = 1) -> str | None:
    state = load_state(target) or State()
    return _next_split(rules, state.splits, images)


def _next_split(rules: Rules, counts: Mapping[str, int], images: int = 1) -> str | None:
    if not rules.splits:
        return None
    total = sum(counts.values()) + images
    return max(rules.splits, key=lambda name: rules.splits[name] * total - counts.get(name, 0))


def _register_next_image(
    target: Path, labels: dict[str, int], rules: Rules, chosen: str | None
) -> tuple[State, str | None]:
    state = _read_state(target) or State(layout=rules.layout)
    if state.layout != rules.layout:
        raise ValueError(f"the dataset {target.name} was started with another layout")
    check_split(rules, chosen)
    split = chosen or _next_split(rules, state.splits)
    if split is not None:
        state.splits[split] = state.splits.get(split, 0) + 1
    for label in labels:
        state.labels.setdefault(label, len(state.labels) + 1)
    if len(state.labels) > MAX_LABELS:
        raise ValueError(f"a dataset holds at most {MAX_LABELS} labels")
    state.next_number += 1
    target.mkdir(parents=True, exist_ok=True)
    _write_json(_state_path(target), state.model_dump())
    return state, split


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
    numbered = sorted(
        (path for path in folder.glob("*.json") if re.fullmatch(r"\d{4,}", path.stem)),
        key=lambda path: int(path.stem),
    )
    # an empty json holds the number of a render that has not finished
    found = [(path, _read_plain(path)) for path in numbered if path.stat().st_size]
    renders = [(path, plain) for path, plain in found if (folder / plain.image).is_file()]
    if not renders:
        raise ValueError(f"no renders in {folder}")
    kept = {path for path, _ in renders}
    return renders, [path.name for path in numbered if path not in kept]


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
    _write_json(metadata, render | {"image": image.name, "format": spec.blender_format})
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
    boxes = visible_boxes(metadata.with_name(render["object_mask"]))
    for entry in render["objects"]:
        entry["box_px"] = boxes.get(entry["id"])
    _write_json(metadata, render)


def _ids(path: Path) -> set[int]:
    with Image.open(path) as image:
        return set(memoryview(image.tobytes()).cast("B" if image.mode == "L" else "H"))


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
