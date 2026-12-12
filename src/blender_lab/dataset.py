import json
import re
from pathlib import Path
from typing import Any

from PIL import Image
from pydantic import BaseModel, ConfigDict


class PlainRender(BaseModel):
    model_config = ConfigDict(extra="allow")

    image: str
    mask: str | None = None
    object_mask: str | None = None
    labels: dict[str, int] = {}
    objects: list[dict[str, Any]] = []
    camera: dict[str, Any]
    target: dict[str, Any] | None = None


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
