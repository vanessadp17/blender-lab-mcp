import json
import re
import runpy
import shutil
import sys
import traceback
from collections.abc import Callable
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from PIL import Image
from pydantic import BaseModel, ConfigDict

MAX_LABELS = 255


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


def default_layout(render: Render, out: Path) -> None:
    row: dict[str, Any] = {}
    for key, folder, source in (
        ("file_name", "images", render.image),
        ("mask_file_name", "masks", render.mask),
        ("object_mask_file_name", "object_masks", render.object_mask),
    ):
        row[key] = None
        if source is not None:
            row[key] = f"{folder}/{render.name}{source.suffix}"
            (out / folder).mkdir(exist_ok=True)
            shutil.copyfile(source, out / row[key])
    row["labels"] = None if render.labels is None else list(render.labels)
    row |= render.model_dump(mode="json", include={"objects", "camera", "target"})
    _write_json(out / "labels.json", render.all_labels)
    with (out / "metadata.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_layout(script: Path) -> Layout:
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
    with TemporaryDirectory() as work:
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
        )
        try:
            # stdout carries the mcp protocol
            with redirect_stdout(sys.stderr):
                save(render, target)
        except (Exception, SystemExit) as exc:
            raise LayoutError(f"the layout failed:\n{traceback.format_exc()}") from exc
    return render


def _take_number(target: Path, labels: dict[str, int]) -> State:
    path = target.with_name(f"{target.name}.state.json")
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
    labels = objects = None
    if plain.mask is not None:
        ids = _ids(path.with_name(plain.mask))
        labels = [label for label, number in plain.labels.items() if number in ids]
    if plain.object_mask is not None:
        ids = _ids(path.with_name(plain.object_mask))
        objects = [entry for entry in plain.objects if entry["id"] in ids]
    return labels, objects


def _ids(path: Path) -> set[int]:
    with Image.open(path) as image:
        return set(memoryview(image.tobytes()).cast("B" if image.mode == "L" else "H"))


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
