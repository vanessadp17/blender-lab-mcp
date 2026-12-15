import re
from pathlib import Path
from typing import Any

from PIL import Image
from pydantic import BaseModel, ConfigDict

from syren.dataset.state import write_json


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


def build_index(folder: Path) -> tuple[Path, list[str]]:
    renders, skipped = plain_renders(folder)
    entries: list[dict[str, Any]] = []
    for path, plain in renders:
        labels, objects = visible(path, plain)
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
    write_json(path, index)
    return path, skipped


def plain_renders(folder: Path) -> tuple[list[tuple[Path, PlainRender]], list[str]]:
    numbered = sorted(
        (path for path in folder.glob("*.json") if re.fullmatch(r"\d{4,}", path.stem)),
        key=lambda path: int(path.stem),
    )
    # an empty json holds the number of a render that has not finished
    found = [(path, read_plain(path)) for path in numbered if path.stat().st_size]
    renders = [(path, plain) for path, plain in found if (folder / plain.image).is_file()]
    if not renders:
        raise ValueError(f"no renders in {folder}")
    kept = {path for path, _ in renders}
    return renders, [path.name for path in numbered if path not in kept]


def read_plain(path: Path) -> PlainRender:
    try:
        return PlainRender.model_validate_json(path.read_bytes())
    except ValueError as exc:
        raise ValueError(f"{path} is not the json of a render: {exc}") from exc


def visible(path: Path, plain: PlainRender) -> tuple[list[str] | None, list[dict[str, Any]] | None]:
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


def _ids(path: Path) -> set[int]:
    with Image.open(path) as image:
        return set(memoryview(image.tobytes()).cast("B" if image.mode == "L" else "H"))
