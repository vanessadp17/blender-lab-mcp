import json
import posixpath
import shutil
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, TypeGuard

from PIL import Image

from syren.dataset.dataset import Layout, LayoutError, Render
from syren.dataset.layouts import (
    PIXEL_FORMATS,
    FileEntry,
    LayoutFile,
    check_path,
    fill,
    is_object,
    safe_name,
)
from syren.dataset.regions import visible_boxes
from syren.dataset.samples import SAMPLE_CAMERA, SAMPLE_TARGET
from syren.dataset.state import Rules, StoredLayout

JPEG_QUALITY = 95
LOOPS = {"images": {"image"}, "objects": {"image", "object"}, "labels": {"label"}}
SCOPE_HINTS = {
    "image": "a file per image, or an images or objects loop",
    "object": "an objects loop",
    "label": "a labels loop, or {label} in the path",
}


@dataclass(frozen=True)
class Context:
    render: Render
    size: tuple[int, int]
    paths: Mapping[str, str | None]
    folder: str
    one_image: bool
    label: str | None = None
    entry: dict[str, Any] = field(default_factory=dict[str, Any])

    @property
    def objects(self) -> list[dict[str, Any]]:
        found = self.render.objects or []
        return [o for o in found if self.label is None or o["label"] == self.label]

    @property
    def labels(self) -> list[str]:
        names = (self.render.labels or {}) if self.one_image else self.render.all_labels
        return sorted(names, key=lambda name: self.render.all_labels[name])


@dataclass(frozen=True)
class FieldSpec:
    scope: str | None
    about: str
    get: Callable[[Context], Any]
    needs: frozenset[str] = frozenset()


def _xyxy(box: list[float], _size: tuple[int, int]) -> list[float]:
    return box


def _xywh(box: list[float], _size: tuple[int, int]) -> list[float]:
    left, top, right, bottom = box
    return [left, top, round(right - left, 2), round(bottom - top, 2)]


def _cxcywh_norm(box: list[float], size: tuple[int, int]) -> list[float]:
    (left, top, right, bottom), (width, height) = box, size
    values = (
        (left + right) / 2 / width,
        (top + bottom) / 2 / height,
        (right - left) / width,
        (bottom - top) / height,
    )
    return [round(value, 6) for value in values]


def _box_fields() -> Iterator[tuple[str, FieldSpec]]:
    for word, what in (("box", "visible part"), ("full_box", "whole object")):
        for style, about, convert in (
            ("xyxy", "left, top, right, bottom in pixels", _xyxy),
            ("xywh", "left, top, width, height in pixels", _xywh),
            ("cxcywh_norm", "centre x, centre y, width, height from 0 to 1", _cxcywh_norm),
        ):

            def get(ctx: Context, key: str = f"{word}_px", convert: Any = convert) -> Any:
                box = ctx.entry[key]
                return None if box is None else convert(box, ctx.size)

            yield (
                f"object.{word}.{style}",
                FieldSpec("object", f"box of the {what}: {about}", get, frozenset({word})),
            )


def _nested_fields(name: str, sample: Any) -> Iterator[tuple[str, FieldSpec]]:
    first, *keys = name.split(".")

    def get(ctx: Context) -> Any:
        value: Any = getattr(ctx.render, first)
        for key in keys:
            value = value.get(key) if is_object(value) else None
        return value

    if not is_object(sample):
        about = "null when not set" if sample is None else f"such as {json.dumps(sample)}"
        yield name, FieldSpec("image", about, get)
        return
    yield name, FieldSpec("image", f"all {name} values in one object", get)
    for key, value in sample.items():
        yield from _nested_fields(f"{name}.{key}", value)


FIELDS: dict[str, FieldSpec] = {
    "project": FieldSpec(None, "name of the project", lambda ctx: ctx.render.project),
    "dataset": FieldSpec(None, "name of the dataset", lambda ctx: ctx.render.dataset),
    "number": FieldSpec(
        "image", "number of the image in the dataset, from 1", lambda ctx: ctx.render.number
    ),
    "name": FieldSpec(
        "image", "name of the image without its extension", lambda ctx: ctx.render.name
    ),
    "split": FieldSpec(
        "image", "split of the image, null without splits", lambda ctx: ctx.render.split
    ),
    "width": FieldSpec("image", "width of the image in pixels", lambda ctx: ctx.size[0]),
    "height": FieldSpec("image", "height of the image in pixels", lambda ctx: ctx.size[1]),
    "labels": FieldSpec(
        "image",
        "names of the labels visible in the image",
        lambda ctx: ctx.labels,
        frozenset({"objects"}),
    ),
    "depth_unit_mm": FieldSpec(
        "image", "millimetres for each step of a depth pixel", lambda ctx: ctx.render.depth_unit_mm
    ),
    **dict(_nested_fields("camera", SAMPLE_CAMERA)),
    **dict(_nested_fields("target", SAMPLE_TARGET)),
    "object.id": FieldSpec(
        "object", "id of the object in the object mask of its image", lambda ctx: ctx.entry["id"]
    ),
    "object.name": FieldSpec(
        "object", "name of the object in Blender", lambda ctx: ctx.entry["name"]
    ),
    "object.label": FieldSpec("object", "label of the object", lambda ctx: ctx.entry["label"]),
    "object.label_id": FieldSpec(
        "object",
        "id of its label in the whole dataset, from 1",
        lambda ctx: _label_id(ctx, ctx.entry["label"]),
    ),
    "object.class_index": FieldSpec(
        "object", "label id counted from 0", lambda ctx: _label_id(ctx, ctx.entry["label"]) - 1
    ),
    "object.parent_id": FieldSpec(
        "object",
        "id of the labelled object it belongs to, or null",
        lambda ctx: ctx.entry["parent_id"],
    ),
    **dict(_box_fields()),
    "label.id": FieldSpec(
        "label",
        "id of the label in the whole dataset, from 1",
        lambda ctx: _label_id(ctx, ctx.label),
    ),
    "label.name": FieldSpec("label", "the label itself", lambda ctx: ctx.label),
    "label.class_index": FieldSpec(
        "label", "label id counted from 0", lambda ctx: _label_id(ctx, ctx.label) - 1
    ),
}


def _label_id(ctx: Context, label: Any) -> int:
    return ctx.render.all_labels[label]


def _file_path(ctx: Context, key: str) -> str | None:
    path = ctx.paths[key]
    return None if path is None else posixpath.relpath(path, ctx.folder or ".")


def _is_list(value: object) -> TypeGuard[list[Any]]:
    return isinstance(value, list)


def _field_name(value: Any) -> str | None:
    if isinstance(value, str) and value.startswith("$") and not value.startswith("$$"):
        return value[1:]
    return None


class _BodyCheck:
    def __init__(self, layout: LayoutFile, entry: FileEntry) -> None:
        self.entry = entry
        self.files = {
            key
            for key, other in layout.files.items()
            if other.per_image and (entry.per_label or not other.per_label)
        }

    def needs(self) -> Iterator[str]:
        body, suffix = self.entry.body, self.entry.suffix
        if suffix in {".txt", ".jsonl"} and not (is_object(body) and "$each" in body):
            raise ValueError(f"the body of {self.entry.path} has to be a loop, one row per line")
        if suffix == ".txt" and is_object(body.get("row")):
            raise ValueError(f"{self.entry.path} needs a row of values, txt has no keys")
        scopes: set[str] = set()
        if self.entry.per_image:
            scopes.add("image")
        if self.entry.per_label:
            scopes.add("label")
        yield from self._walk(body, scopes, None)

    def _walk(self, node: Any, scopes: set[str], loop: str | None) -> Iterator[str]:
        name = _field_name(node)
        if name is not None:
            yield from self._field(name, scopes)
        elif _is_list(node):
            for value in node:
                yield from self._walk(value, scopes, loop)
        elif is_object(node):
            if "$each" in node:
                yield from self._loop(node, scopes, loop)
                return
            for key, value in node.items():
                if key.startswith("$"):
                    raise ValueError(f"{self.entry.path} has an unknown key {key}, only $each is")
                yield from self._walk(value, scopes, loop)

    def _loop(self, node: dict[str, Any], scopes: set[str], outer: str | None) -> Iterator[str]:
        kind = node["$each"]
        if kind not in LOOPS:
            raise ValueError(f"$each takes images, objects or labels, not {kind!r}")
        if node.keys() != {"$each", "row"}:
            raise ValueError(f"a loop over {kind} has $each and a row, and nothing else")
        if outer is not None and (outer != "images" or kind == "images"):
            raise ValueError(f"a loop over {kind} cannot be inside a loop over {outer}")
        if kind == "objects" or (kind == "labels" and "image" in scopes):
            yield "objects"
        yield from self._walk(node["row"], scopes | LOOPS[kind], kind)

    def _field(self, name: str, scopes: set[str]) -> Iterator[str]:
        if name.startswith("file."):
            if name.removeprefix("file.") not in self.files:
                raise ValueError(
                    f"${name} is not a file with one path for each image; "
                    f"use {', '.join(sorted(self.files)) or 'none here'}"
                )
            scope, needs = "image", frozenset[str]()
        elif name in FIELDS:
            scope, needs = FIELDS[name].scope, FIELDS[name].needs
        else:
            raise ValueError(f"unknown field ${name}; a plain $ at the start is written as $$")
        if scope is not None and scope not in scopes:
            raise ValueError(f"${name} in {self.entry.path} needs {SCOPE_HINTS[scope]}")
        yield from needs


def _expand(node: Any, ctx: Context) -> Any:
    name = _field_name(node)
    if name is not None:
        is_file = name.startswith("file.")
        return _file_path(ctx, name.removeprefix("file.")) if is_file else FIELDS[name].get(ctx)
    if isinstance(node, str):
        return node.removeprefix("$")
    if _is_list(node):
        return [_expand(value, ctx) for value in node]
    if is_object(node):
        if "$each" in node:
            return [_expand(node["row"], each) for each in _each(node["$each"], ctx)]
        return {key: _expand(value, ctx) for key, value in node.items()}
    return node


def _each(kind: str, ctx: Context) -> list[Context]:
    if kind == "images":
        return [replace(ctx, one_image=True)]
    if kind == "objects":
        return [replace(ctx, one_image=True, entry=entry) for entry in ctx.objects]
    return [replace(ctx, label=label) for label in ctx.labels]


def _grow(node: Any, old: Any, new: Any) -> Any:
    if is_object(node):
        if "$each" in node:
            return new if node["$each"] == "labels" or not _is_list(old) else [*old, *new]
        known = old if is_object(old) else {}
        return {key: _grow(value, known.get(key), new[key]) for key, value in node.items()}
    if _is_list(node) and _is_list(old) and len(old) == len(node):
        return [_grow(*values) for values in zip(node, old, new, strict=True)]
    return new


def _cells(value: Any) -> Iterator[str]:
    if _is_list(value):
        for item in value:
            yield from _cells(item)
    elif value is None:
        yield "nan"
    elif isinstance(value, str):
        yield " ".join(value.split())
    elif isinstance(value, float):
        text = f"{value:.6f}".rstrip("0").rstrip(".")
        yield "0" if text == "-0" else text
    else:
        yield json.dumps(value)


def _lines(suffix: str, rows: list[Any]) -> str:
    if suffix == ".txt":
        return "".join(" ".join(_cells(row)) + "\n" for row in rows)
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


def _pretty(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def _write(path: Path, text: str, mode: str = "w") -> None:
    with path.open(mode, encoding="utf-8", newline="\n") as file:
        file.write(text)


def _save_pixels(source: Path, path: Path, quality: int | None) -> None:
    if PIXEL_FORMATS.get(source.suffix) == PIXEL_FORMATS[path.suffix]:
        shutil.copyfile(source, path)
        return
    with Image.open(source) as image:
        if PIXEL_FORMATS[path.suffix] == "JPEG":
            image.convert("RGB").save(path, quality=quality or JPEG_QUALITY)
        else:
            image.save(path)


@dataclass(frozen=True)
class _Job:
    entry: FileEntry
    path: str
    context: Context


class _Writer:
    def __init__(self, layout: LayoutFile, needs: frozenset[str]) -> None:
        self.layout = layout
        self.needs = needs
        self.shared: dict[Path, Any] = {}

    def save(self, render: Render, out: Path) -> None:
        jobs = list(self._jobs(self._with_boxes(render)))
        self._check(jobs, out)
        for job in jobs:
            path = out / job.path
            path.parent.mkdir(parents=True, exist_ok=True)
            if job.entry.source is not None:
                _save_pixels(getattr(render, job.entry.source), path, job.entry.quality)
            else:
                self._save_data(job, path)

    def finish(self) -> None:
        for path, value in self.shared.items():
            partial = path.with_name(f"{path.name}.tmp")
            _write(partial, _pretty(value))
            partial.replace(path)
        self.shared.clear()

    def _with_boxes(self, render: Render) -> Render:
        objects = render.objects or []
        if "box" not in self.needs or render.object_mask is None:
            return render
        boxes = visible_boxes(render.object_mask)
        boxed = [entry | {"box_px": boxes[entry["id"]]} for entry in objects]
        return render.model_copy(update={"objects": boxed})

    def _jobs(self, render: Render) -> Iterator[_Job]:
        with Image.open(render.image) as image:
            size = image.size
        for key, entry in self.layout.files.items():
            for label in (render.labels or {}) if entry.per_label else (None,):
                paths = {name: self._path(name, render, label) for name in self.layout.files}
                path = paths[key]
                if path is not None:
                    folder = posixpath.dirname(path)
                    yield _Job(
                        entry, path, Context(render, size, paths, folder, entry.per_image, label)
                    )

    def _path(self, key: str, render: Render, label: str | None) -> str | None:
        entry = self.layout.files[key]
        if entry.source is not None and getattr(render, entry.source) is None:
            return None
        values = {
            "name": safe_name(render.name),
            "split": render.split or "",
            "label": safe_name(label or ""),
            "project": safe_name(render.project),
            "dataset": safe_name(render.dataset),
        }
        return fill(entry.path, values, render.number)

    def _check(self, jobs: list[_Job], out: Path) -> None:
        folders: dict[str, str] = {}
        if jobs and any(entry.per_label for entry in self.layout.files.values()):
            for label in jobs[0].context.render.all_labels:
                other = folders.setdefault(safe_name(label).casefold(), label)
                if other != label:
                    raise LayoutError(f"the labels {other} and {label} give the same path")
        seen: set[str] = set()
        for job in jobs:
            check_path(job.path)
            if job.path.casefold() in seen:
                raise LayoutError(f"two files of the layout have the same path {job.path}")
            seen.add(job.path.casefold())
            path = out / job.path
            if job.entry.per_image and (path.exists() or path in self.shared):
                raise LayoutError(f"{job.path} already exists in the dataset")

    def _save_data(self, job: _Job, path: Path) -> None:
        entry, body = job.entry, job.entry.body
        value = _expand(body, job.context)
        if entry.suffix in {".txt", ".jsonl"}:
            whole = entry.per_image or body["$each"] == "labels"
            _write(path, _lines(entry.suffix, value), "w" if whole else "a")
        elif entry.per_image:
            _write(path, _pretty(value))
        else:
            old = self.shared.get(path)
            if old is None and path.exists():
                old = json.loads(path.read_text(encoding="utf-8"))
            self.shared[path] = _grow(body, old, value)


def compile_layout(name: str, resolved: dict[str, Any]) -> tuple[Layout, Rules]:
    layout = LayoutFile.model_validate(resolved)
    needs: set[str] = set()
    for entry in layout.files.values():
        if entry.per_label:
            needs.add("objects")
        if entry.source is None:
            needs.update(_BodyCheck(layout, entry).needs())
        elif entry.source != "image":
            needs.add(entry.source)
    writer = _Writer(layout, frozenset(needs))
    rules = Rules(
        splits=layout.split or {},
        needs=writer.needs,
        layout=StoredLayout(name=name, layout=resolved),
        finish=writer.finish,
    )
    if layout.name is not None:
        rules = replace(rules, name=_namer(layout.name))
    return writer.save, rules


def _namer(template: str) -> Callable[[str, str, int, str | None], str]:
    def name(project: str, dataset: str, number: int, split: str | None) -> str:
        values = {"project": safe_name(project), "dataset": dataset, "split": split or ""}
        return fill(template, values, number)

    return name
