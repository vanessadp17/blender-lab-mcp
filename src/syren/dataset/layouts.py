import json
import math
import re
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import Annotated, Any, Literal, TypeGuard

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from syren import config
from syren.profiles import PLAIN_NAME, find_files

BUILTIN_DIR = Path(__file__).parents[1] / "builtin" / "dataset_layouts"
PIXEL_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}
DATA_SUFFIXES = (".json", ".jsonl", ".txt", ".yaml")
NAME_PLACEHOLDERS = {"#", "project", "dataset", "split"}
PLACEHOLDER = re.compile(r"\{(?:(#)(?::0([1-9])d)?|(name|split|label|project|dataset))\}")
UNSAFE = re.compile(r'[<>:"|?*\\/\x00-\x1f]')
RESERVED = re.compile(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?")

Key = Annotated[str, StringConstraints(pattern=f"^{PLAIN_NAME.pattern}$")]
SplitName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,40}$")]
Ratio = Annotated[float, Field(gt=0, le=1)]


def is_object(value: object) -> TypeGuard[dict[str, Any]]:
    return isinstance(value, dict)


def placeholders(template: str) -> set[str]:
    rest = PLACEHOLDER.sub("", template)
    if "{" in rest or "}" in rest:
        raise ValueError(
            f"{template!r} has an unknown placeholder; use {{#}}, {{#:05d}}, {{name}}, {{split}}, "
            "{label}, {project} or {dataset}"
        )
    return {match[1] or match[3] for match in PLACEHOLDER.finditer(template)}


def fill(template: str, values: Mapping[str, str], number: int) -> str:
    return PLACEHOLDER.sub(
        lambda match: str(number).zfill(int(match[2] or 1)) if match[1] else values[match[3]],
        template,
    )


def check_path(path: str) -> None:
    for part in path.split("/"):
        bad_ends = not part or part.startswith(" ") or part.endswith((" ", "."))
        if bad_ends or UNSAFE.search(part) or RESERVED.fullmatch(part):
            raise ValueError(f"path {path!r} must stay in the dataset and be valid on Windows")


def safe_name(value: str) -> str:
    name = UNSAFE.sub("_", value).strip(" .") or "_"
    return f"_{name}" if RESERVED.fullmatch(name) else name


def _check_template(template: str) -> set[str]:
    used = placeholders(template)
    check_path(
        fill(template, dict.fromkeys(("name", "split", "label", "project", "dataset"), "x"), 1)
    )
    return used


class FileEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str
    source: Literal["image", "mask", "object_mask", "depth", "normals"] | None = None
    quality: Annotated[int, Field(ge=1, le=100)] | None = None
    body: Any = None

    @property
    def suffix(self) -> str:
        return PurePosixPath(self.path).suffix

    @property
    def per_image(self) -> bool:
        return not placeholders(self.path).isdisjoint({"#", "name"})

    @property
    def per_label(self) -> bool:
        return "label" in placeholders(self.path)

    @model_validator(mode="after")
    def _makes_sense(self) -> "FileEntry":
        _check_template(self.path)
        if (self.source is None) == ("body" not in self.model_fields_set):
            raise ValueError(f"{self.path} needs either a source or a body")
        if self.source is not None:
            self._check_pixels()
        elif self.suffix not in DATA_SUFFIXES:
            raise ValueError(
                f"{self.path} has a body, so it must end in {', '.join(DATA_SUFFIXES)}"
            )
        if self.quality is not None and PIXEL_FORMATS.get(self.suffix) != "JPEG":
            raise ValueError(f"{self.path} takes no quality, only jpg does")
        return self

    def _check_pixels(self) -> None:
        if self.suffix not in PIXEL_FORMATS:
            raise ValueError(
                f"{self.path} has a source, so it must end in {', '.join(PIXEL_FORMATS)}"
            )
        if self.source != "image" and self.suffix != ".png":
            raise ValueError(f"{self.source} can only be png, jpg would change its values")
        if not self.per_image:
            raise ValueError(f"{self.path} must be one file per image, with {{#}} or {{name}}")


class LayoutFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    description: str = ""
    name: str | None = None
    split: dict[SplitName, Ratio] | None = None
    files: dict[Key, FileEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def _fits_together(self) -> "LayoutFile":
        paths = [entry.path.casefold() for entry in self.files.values()]
        if len(set(paths)) < len(paths):
            raise ValueError("two files have the same path")
        if self.split is not None and (
            not math.isclose(sum(self.split.values()), 1, abs_tol=1e-3)
            or len({name.casefold() for name in self.split}) < len(self.split)
        ):
            raise ValueError("split needs different names and ratios that add up to 1")
        self._check_name()
        used = {word for entry in self.files.values() for word in placeholders(entry.path)}
        if self.split is None and "split" in used:
            raise ValueError("a path uses {split}, so the layout needs a split with ratios")
        return self

    def _check_name(self) -> None:
        if self.name is None:
            return
        used = _check_template(self.name)
        allowed = NAME_PLACEHOLDERS if self.split else NAME_PLACEHOLDERS - {"split"}
        if "#" not in used or "/" in self.name or not used <= allowed:
            raise ValueError(
                f"name {self.name!r} needs {{#}} and no folder, and can use {{project}}, "
                "{dataset} and, with a split, {split}"
            )


def custom_dir() -> Path:
    return config.config_path().parent / "dataset_layouts"


def load(name: str) -> dict[str, Any]:
    return resolve(_read(name), (name,))


def resolve(layout: dict[str, Any], seen: tuple[str, ...] = ()) -> dict[str, Any]:
    changes = {key: value for key, value in layout.items() if key != "extends"}
    parent = layout.get("extends")
    if parent is None:
        return changes
    if not isinstance(parent, str):
        raise ValueError(f"extends must be the name of a layout, not {parent!r}")  # noqa: TRY004 - callers show ValueError
    if parent in seen:
        raise ValueError(f"layouts extend each other: {' -> '.join((*seen, parent))}")
    return merge(resolve(_read(parent), (*seen, parent)), changes)


def merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in patch.items():
        if value is None:
            merged.pop(key, None)
        elif is_object(value):
            old = merged.get(key)
            merged[key] = merge(old if is_object(old) else {}, value)
        else:
            merged[key] = value
    return merged


def _read(name: str) -> dict[str, Any]:
    files = find_files(BUILTIN_DIR, custom_dir())
    if name not in files:
        raise ValueError(f"unknown layout {name!r}; available: {', '.join(sorted(files))}")
    return read_layout(files[name][0])


def read_layout(path: Path) -> dict[str, Any]:
    try:
        layout: object = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"{path} is not valid json: {exc}") from exc
    if not is_object(layout):
        raise ValueError(f"the layout {path} must be a json object")
    return layout
