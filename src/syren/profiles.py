import math
import re
from pathlib import Path
from typing import Annotated, Any, Self, cast

from PIL import Image, UnidentifiedImageError
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    ValidationError,
    model_validator,
)

FULL_FRAME_DIAGONAL_MM = 43.267
BUILTIN_DIR = Path(__file__).parent / "assets" / "camera_profiles"
CUSTOM_DIR = "custom"
PLAIN_NAME = re.compile(r"[a-z][a-z0-9_]{0,39}")
EXIF_IFD = 0x8769
FOCAL_LENGTH = 37386
FOCAL_LENGTH_35 = 41989
F_NUMBER = 33437

Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]


class Lens(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    focal_length_mm: Positive
    equivalent_focal_mm: Positive | None = None
    sensor_width_mm: Positive | None = None
    resolution_px: tuple[PositiveInt, PositiveInt]
    f_number: Positive
    source: str = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _is_not_the_old_format(cls, data: object) -> object:
        origin = cast("Any", data).get("sensor_width_from") if isinstance(data, dict) else None
        if origin is not None:
            spare = "sensor_width_mm" if origin == "exif" else "equivalent_focal_mm"
            raise ValueError(f"old profile format, delete sensor_width_from and {spare}")
        return cast("object", data)

    @model_validator(mode="after")
    def _one_sensor_size(self) -> Self:
        if (self.equivalent_focal_mm is None) == (self.sensor_width_mm is None):
            raise ValueError("give one of equivalent_focal_mm and sensor_width_mm")
        return self

    def sensor_sizes(self) -> dict[str, float]:
        width_px, height_px = self.resolution_px
        shape = width_px / math.hypot(width_px, height_px)
        # the two sizes of a lens always have this product, so each gives the other
        product = self.focal_length_mm * FULL_FRAME_DIAGONAL_MM * shape
        width = self.sensor_width_mm or product / cast("float", self.equivalent_focal_mm)
        return {"equivalent_focal_mm": product / width, "sensor_width_mm": width}


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    maker: str = Field(min_length=1)
    lenses: dict[str, Lens] = Field(min_length=1)


def find_files(builtin_dir: Path, custom_dir: Path) -> dict[str, tuple[Path, bool]]:
    found: dict[str, tuple[Path, bool]] = {}
    for folder, custom in ((builtin_dir, False), (custom_dir, True)):
        if folder.is_dir():
            found.update({p.stem: (p, custom) for p in sorted(folder.glob("*.json"))})
    return found


def _read(path: Path) -> Profile:
    try:
        return Profile.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as exc:
        faults = (f"{'.'.join(map(str, e['loc'])) or 'file'}: {e['msg']}" for e in exc.errors())
        raise ValueError(f"{path} is not a valid profile; {'; '.join(faults)}") from exc
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path} is not a valid profile; it is not utf-8 text") from exc


def load_profile(profiles_dir: Path, slug: str) -> Profile:
    files = find_files(BUILTIN_DIR, profiles_dir / CUSTOM_DIR)
    if slug not in files:
        raise ValueError(f"unknown profile {slug!r}; available: {', '.join(sorted(files))}")
    return _read(files[slug][0])


def load_lens(profiles_dir: Path, slug: str, name: str) -> Lens:
    lenses = load_profile(profiles_dir, slug).lenses
    if name not in lenses:
        raise ValueError(f"profile {slug!r} has no lens {name!r}; it has {', '.join(lenses)}")
    return lenses[name]


def list_profiles(profiles_dir: Path) -> dict[str, list[dict[str, Any]]]:
    listed: list[dict[str, Any]] = []
    broken: list[dict[str, Any]] = []
    files = find_files(BUILTIN_DIR, profiles_dir / CUSTOM_DIR)
    for slug, (path, custom) in sorted(files.items()):
        try:
            profile = _read(path)
        except ValueError as exc:
            broken.append({"slug": slug, "error": str(exc)})
            continue
        listed.append(
            {
                "slug": slug,
                "name": profile.name,
                "maker": profile.maker,
                "custom": custom,
                "lenses": list(profile.lenses),
            }
        )
    return {"profiles": listed, "broken": broken}


def lens_from_exif(path: Path, source: str | None = None) -> Lens:
    try:
        with Image.open(path) as image:
            exif: Any = image.getexif()
            width_px, height_px = max(image.size), min(image.size)
    except FileNotFoundError as exc:
        raise ValueError(f"{path} does not exist") from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"{path} is not an image that can be read") from exc
    tags: dict[int, Any] = exif.get_ifd(EXIF_IFD)
    if not tags:
        raise ValueError(f"{path.name} has no EXIF data; use a jpeg straight from the phone")
    values: list[float] = []
    for tag, name in (
        (FOCAL_LENGTH, "FocalLength"),
        (FOCAL_LENGTH_35, "FocalLengthIn35mmFilm"),
        (F_NUMBER, "FNumber"),
    ):
        if tag not in tags:
            raise ValueError(f"{path.name} has no {name} in its EXIF")
        values.append(float(tags[tag]))
    focal, equivalent, f_number = values
    return Lens(
        focal_length_mm=focal,
        equivalent_focal_mm=equivalent,
        resolution_px=(width_px, height_px),
        f_number=f_number,
        source=source or f"EXIF of {path.name}",
    )


def save_profile(
    profiles_dir: Path,
    slug: str,
    lens_name: str,
    lens: Lens,
    name: str | None = None,
    maker: str = "custom",
) -> Path:
    if not PLAIN_NAME.fullmatch(slug):
        raise ValueError(f"slug {slug!r} must be lowercase letters, digits and underscores")
    if not PLAIN_NAME.fullmatch(lens_name):
        raise ValueError(
            f"lens name {lens_name!r} must be lowercase letters, digits and underscores"
        )
    path = profiles_dir / CUSTOM_DIR / f"{slug}.json"
    if (BUILTIN_DIR / f"{slug}.json").exists() and not path.exists():
        raise ValueError(f"{slug!r} is a built in profile, pick another name")
    lenses: dict[str, Lens] = {}
    if path.exists():
        existing = _read(path)
        lenses = dict(existing.lenses)
        name = name or existing.name
    lenses[lens_name] = lens
    profile = Profile(name=name or slug, maker=maker, lenses=lenses)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(profile.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")
    return path
