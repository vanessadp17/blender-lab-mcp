import math
import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Any, NamedTuple, Self, cast

from PIL import Image, UnidentifiedImageError
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    StringConstraints,
    ValidationError,
    model_validator,
)

FULL_FRAME_DIAGONAL_MM = 43.267
BUILTIN_DIR = Path(__file__).parent / "builtin" / "camera_profiles"
CUSTOM_DIR = "custom"
PLAIN_NAME = re.compile(r"[a-z][a-z0-9_]{0,39}")
_MEGAPIXELS_PATTERN = re.compile(r"(\d+)mp$")
EXIF_IFD = 0x8769
FOCAL_LENGTH = 37386
FOCAL_LENGTH_35 = 41989
F_NUMBER = 33437
_DIGITAL_ZOOM_TAG = 41988
_PHOTO_SHAPES = (4 / 3, 3 / 2)
# iPhones write 1.0003 to 1.002 on photos without zoom
_MAX_UNZOOMED_RATIO = 1.01
# 35mm equivalents are rounded, so a little less is still the full width
FULL_WIDTH = 0.99

Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
ModeName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_]{0,39}$")]


class ZoomStep(NamedTuple):
    zoom_from: float
    lens: str
    mode: str | None = None

    def __str__(self) -> str:
        return f"{self.lens!r} {self.mode}" if self.mode else f"{self.lens!r}"

    def names(self) -> dict[str, str]:
        return {"lens": self.lens} | ({"mode": self.mode} if self.mode else {})


class Mode(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    zoom_from: Positive | None = None
    resolution_px: tuple[PositiveInt, PositiveInt] | None = None
    equivalent_focal_mm: Positive | None = None
    sensor_width_mm: Positive | None = None
    source: str = Field(min_length=1)

    @model_validator(mode="after")
    def _changes_the_lens_in_one_way(self) -> Self:
        sizes = [self.equivalent_focal_mm, self.sensor_width_mm]
        if None not in sizes:
            raise ValueError("give one of equivalent_focal_mm and sensor_width_mm, not both")
        if sizes == [None, None] and self.resolution_px is None:
            raise ValueError("give resolution_px or the size of the sensor, the rest is the lens")
        return self


class LensPoint(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    focal_length_mm: Positive
    f_number: Positive


class Lens(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    zoom_from: Positive | None = None
    focal_length_mm: Positive | None = None
    range: list[LensPoint] | None = Field(default=None, min_length=2)
    equivalent_focal_mm: Positive | None = None
    sensor_width_mm: Positive | None = None
    resolution_px: tuple[PositiveInt, PositiveInt]
    f_number: Positive | None = None
    source: str = Field(min_length=1)
    modes: dict[ModeName, Mode] = {}

    @model_validator(mode="before")
    @classmethod
    def _is_not_the_old_format(cls, data: object) -> object:
        origin = cast("Any", data).get("sensor_width_from") if isinstance(data, dict) else None
        if origin is not None:
            spare = "sensor_width_mm" if origin == "exif" else "equivalent_focal_mm"
            raise ValueError(f"old profile format, delete sensor_width_from and {spare}")
        return cast("object", data)

    @model_validator(mode="after")
    def _one_focal_length_or_a_range(self) -> Self:
        if self.range is None:
            if self.focal_length_mm is None or self.f_number is None:
                raise ValueError("give focal_length_mm and f_number, or a range")
            return self
        single = ("focal_length_mm", "f_number", "equivalent_focal_mm")
        spare = [key for key in single if getattr(self, key) is not None]
        if spare:
            raise ValueError(
                "a range has its own focal lengths and f-numbers, and an equivalent belongs to one "
                f"focal length, so leave out {' and '.join(spare)}"
            )
        if self.sensor_width_mm is None:
            raise ValueError("a range needs sensor_width_mm")
        if any(a.focal_length_mm >= b.focal_length_mm for a, b in pairwise(self.range)):
            raise ValueError("give the points of the range from the wide end to the long end")
        for name, mode in self.modes.items():
            if mode.equivalent_focal_mm is not None:
                raise ValueError(
                    f"the mode {name!r} needs sensor_width_mm in place of equivalent_focal_mm, "
                    "because its lens has a range"
                )
        return self

    @model_validator(mode="after")
    def _a_range_has_no_phone_zoom(self) -> Self:
        starts = [self.zoom_from, *(mode.zoom_from for mode in self.modes.values())]
        if self.range is not None and any(starts):
            raise ValueError("a lens with a range zooms by focal length, so leave out zoom_from")
        return self

    @model_validator(mode="after")
    def _one_sensor_size(self) -> Self:
        if (self.equivalent_focal_mm is None) == (self.sensor_width_mm is None):
            raise ValueError("give one of equivalent_focal_mm and sensor_width_mm")
        return self

    @model_validator(mode="after")
    def _modes_have_the_pixels_they_are_named_for(self) -> Self:
        for name, mode in self.modes.items():
            named = _MEGAPIXELS_PATTERN.search(name)
            width, height = mode.resolution_px or self.resolution_px
            real = width * height / 1e6
            if named and not math.isclose(real, int(named[1]), rel_tol=0.05):
                raise ValueError(
                    f"the mode {name!r} is {width} x {height}, which is {real:.1f} megapixels"
                )
        return self

    def with_mode(self, name: str, mode: Mode) -> "Lens":
        start = mode.zoom_from or (self.modes[name].zoom_from if name in self.modes else None)
        modes = {**self.modes, name: mode.model_copy(update={"zoom_from": start})}
        # a copied model would skip the checks on its modes
        return Lens.model_validate({**dict(self), "modes": modes})

    def in_place_of(self, old: "Lens") -> "Lens":
        start = self.zoom_from or (old.zoom_from if self.range is None else None)
        kept = {"modes": old.modes, "zoom_from": start}
        return Lens.model_validate({**dict(self), **kept})

    def in_mode(self, mode: Mode) -> "Lens":
        size = mode.model_dump(include={"equivalent_focal_mm", "sensor_width_mm"})
        if not any(size.values()):
            size["sensor_width_mm"] = self.sensor_sizes()["sensor_width_mm"]
        return Lens(
            focal_length_mm=self.focal_length_mm,
            range=self.range,
            resolution_px=mode.resolution_px or self.resolution_px,
            f_number=self.f_number,
            source=mode.source,
            **size,
        )

    def detail_width_px(self, part_mm: float) -> int | None:
        smallest = self.sensor_sizes()["sensor_width_mm"] * FULL_WIDTH
        if part_mm >= smallest:
            return None
        photos = [self, *map(self.in_mode, self.modes.values())]
        sizes = [(p.resolution_px[0], p.sensor_sizes()["sensor_width_mm"]) for p in photos]
        return round(part_mm * max(px / width for px, width in sizes if width >= smallest))

    def focal_at(self, focal_mm: float | None = None) -> float:
        if self.range is None:
            return cast("float", self.focal_length_mm)
        wide, long = self.range[0].focal_length_mm, self.range[-1].focal_length_mm
        if focal_mm is None:
            return wide
        if not wide <= focal_mm <= long:
            raise ValueError(f"the lens zooms from {wide:g} to {long:g} mm, not to {focal_mm:g} mm")
        return focal_mm

    def widest_at(self, focal_mm: float) -> float:
        if self.range is None:
            return cast("float", self.f_number)
        below = [point for point in self.range if point.focal_length_mm <= focal_mm][-1]
        above = next(point for point in self.range if point.focal_length_mm >= focal_mm)
        if below.f_number != above.f_number:
            raise ValueError(
                f"the lens opens to f/{below.f_number:g} at {below.focal_length_mm:g} mm and "
                f"f/{above.f_number:g} at {above.focal_length_mm:g} mm, and how wide it opens at "
                f"{focal_mm:g} mm is not known; give f_number"
            )
        return below.f_number

    def sensor_sizes(self, focal_mm: float | None = None) -> dict[str, float]:
        width_px, height_px = self.resolution_px
        shape = width_px / math.hypot(width_px, height_px)
        # the two sizes of a lens always have this product, so each gives the other
        product = self.focal_at(focal_mm) * FULL_FRAME_DIAGONAL_MM * shape
        width = self.sensor_width_mm or product / cast("float", self.equivalent_focal_mm)
        return {"equivalent_focal_mm": product / width, "sensor_width_mm": width}


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    maker: str = Field(min_length=1)
    max_zoom: Positive | None = None
    lenses: dict[str, Lens] = Field(min_length=1)

    @model_validator(mode="after")
    def _zoom_fits_together(self) -> Self:
        steps = self.zoom_steps()
        for one, other in pairwise(steps):
            if one.zoom_from == other.zoom_from:
                raise ValueError(
                    f"{one} and {other} both start at {one.zoom_from:g}x, "
                    "give each its own zoom_from"
                )
        if steps and self.max_zoom is None:
            raise ValueError("zoom_from needs the highest zoom of the phone, give max_zoom")
        if steps and cast("float", self.max_zoom) < steps[-1].zoom_from:
            raise ValueError(
                f"max_zoom is {self.max_zoom:g}x, but {steps[-1]} starts at "
                f"{steps[-1].zoom_from:g}x"
            )
        return self

    def zoom_steps(self) -> list[ZoomStep]:
        steps: list[ZoomStep] = []
        for name, lens in self.lenses.items():
            starts = {None: lens.zoom_from} | {key: m.zoom_from for key, m in lens.modes.items()}
            steps += [ZoomStep(start, name, mode) for mode, start in starts.items() if start]
        return sorted(steps, key=lambda step: step.zoom_from)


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


def load_lens(profiles_dir: Path, slug: str, name: str, mode: str | None = None) -> Lens:
    lenses = load_profile(profiles_dir, slug).lenses
    if name not in lenses:
        raise ValueError(f"profile {slug!r} has no lens {name!r}; it has {', '.join(lenses)}")
    lens = lenses[name]
    if mode is None:
        return lens
    if mode not in lens.modes:
        known = ", ".join(lens.modes) or "none"
        raise ValueError(f"the lens {name!r} of {slug!r} has no mode {mode!r}; it has {known}")
    return lens.in_mode(lens.modes[mode])


def zoom_step(profiles_dir: Path, slug: str, zoom: float) -> ZoomStep:
    profile = load_profile(profiles_dir, slug)
    steps = profile.zoom_steps()
    if not steps:
        raise ValueError(
            f"profile {slug!r} has no zoom values; pick a lens: {', '.join(profile.lenses)}"
        )
    if not steps[0].zoom_from <= zoom <= cast("float", profile.max_zoom):
        raise ValueError(
            f"profile {slug!r} zooms from {steps[0].zoom_from:g}x to {profile.max_zoom:g}x, "
            f"not {zoom:g}x"
        )
    return [step for step in steps if step.zoom_from <= zoom][-1]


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
                "lenses": [
                    {
                        "name": name,
                        **lens.model_dump(include={"range"}, exclude_none=True),
                        "modes": list(lens.modes),
                    }
                    for name, lens in profile.lenses.items()
                ],
                "zoom": _zoom(profile),
            }
        )
    return {"profiles": listed, "broken": broken}


def _zoom(profile: Profile) -> dict[str, Any] | None:
    steps = [{"zoom_from": step.zoom_from, **step.names()} for step in profile.zoom_steps()]
    return {"max_zoom": profile.max_zoom, "steps": steps} if steps else None


@dataclass(frozen=True)
class _Photo:
    focal_mm: float
    equivalent_mm: float
    f_number: float
    zoom: float
    size_px: tuple[int, int]


def _read_photo(path: Path) -> _Photo:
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
    zoom = float(tags.get(_DIGITAL_ZOOM_TAG, 1))
    zoom = zoom if zoom > _MAX_UNZOOMED_RATIO else 1
    return _Photo(focal, equivalent, f_number, zoom, (width_px, height_px))


def lens_from_exif(path: Path, source: str | None = None) -> Lens:
    photo = _read_photo(path)
    if photo.zoom > 1:
        raise ValueError(
            f"{path.name} has {photo.zoom:g}x digital zoom; take it without zoom, "
            "or save it as a mode of its lens"
        )
    return Lens(
        focal_length_mm=photo.focal_mm,
        equivalent_focal_mm=photo.equivalent_mm,
        resolution_px=photo.size_px,
        f_number=photo.f_number,
        source=source or f"EXIF of {path.name}",
    )


def mode_from_exif(path: Path, lens_name: str, lens: Lens, source: str | None = None) -> Mode:
    photo = _read_photo(path)
    if not _same_focal(photo.focal_mm, lens):
        raise ValueError(
            f"{path.name} was taken with a {photo.focal_mm:g} mm lens, "
            f"and the lens {lens_name!r} is {_focal_span(lens)} mm"
        )
    equivalent = photo.equivalent_mm
    # some phones put the zoom in the equivalent and some do not, so it must not count twice
    if photo.zoom > 1 and equivalent / _equivalent_focal_at(lens, photo.focal_mm) < math.sqrt(
        photo.zoom
    ):
        equivalent *= photo.zoom
    part = not _same_equivalent(equivalent, _equivalent_focal_at(lens, photo.focal_mm))
    if not part and photo.size_px == lens.resolution_px:
        raise ValueError(
            f"{path.name} has the same size and view as the default photo of {lens_name!r}, "
            "so it is not another mode"
        )
    mode = Mode(
        resolution_px=photo.size_px,
        equivalent_focal_mm=equivalent if part else None,
        source=source or f"EXIF of {path.name}",
    )
    if not part or lens.range is None:
        return mode
    # an equivalent belongs to one focal length, the width of the sensor to all of them
    here = Lens(
        focal_length_mm=photo.focal_mm,
        equivalent_focal_mm=equivalent,
        resolution_px=photo.size_px,
        f_number=photo.f_number,
        source=mode.source,
    )
    width = here.sensor_sizes()["sensor_width_mm"]
    return mode.model_copy(update={"equivalent_focal_mm": None, "sensor_width_mm": width})


def refuse_zoomed(profiles_dir: Path, slug: str, lens: Lens) -> None:
    path = _custom_path(profiles_dir, slug)
    focal, equivalent = lens.focal_at(), _equivalent_focal_at(lens, lens.focal_at())
    for name, saved in _read(path).lenses.items() if path.exists() else ():
        expected = _equivalent_focal_at(saved, focal)
        if _same_focal(focal, saved) and not _same_equivalent(equivalent, expected):
            raise ValueError(
                f"the photo has the same {focal:g} mm as the saved lens {name!r}, "
                f"but a 35mm equivalent of {equivalent:g} and not {expected:g}, so it is "
                "probably zoomed; save it as a mode of that lens, or if the saved lens is wrong, "
                "correct it with save_profile"
            )


def shape_warning(size_px: tuple[int, int]) -> str | None:
    width, height = size_px
    if any(math.isclose(width / height, shape, rel_tol=0.01) for shape in _PHOTO_SHAPES):
        return None
    return (
        f"{width} x {height} is not 4:3 or 3:2, so it is probably cropped; "
        "check that this is the full photo of the lens"
    )


def _focal_span(lens: Lens) -> str:
    ends = [point.focal_length_mm for point in lens.range or ()]
    return f"{ends[0]:g} to {ends[-1]:g}" if ends else f"{lens.focal_at():g}"


def _nearest_focal(lens: Lens, focal_mm: float) -> float:
    if lens.range is None:
        return lens.focal_at()
    return min(max(focal_mm, lens.range[0].focal_length_mm), lens.range[-1].focal_length_mm)


def _same_focal(focal_mm: float, lens: Lens) -> bool:
    # an iOS update changed the 6.86 mm of one lens to 6.765
    return math.isclose(focal_mm, _nearest_focal(lens, focal_mm), rel_tol=0.02)


def _equivalent_focal_at(lens: Lens, focal_mm: float) -> float:
    return lens.sensor_sizes(_nearest_focal(lens, focal_mm))["equivalent_focal_mm"]


def _same_equivalent(equivalent_mm: float, expected_mm: float) -> bool:
    # exif rounds it to whole millimetres
    return abs(equivalent_mm - expected_mm) < 1


def save_profile(
    profiles_dir: Path,
    slug: str,
    lens_name: str,
    lens: Lens,
    name: str | None = None,
    max_zoom: float | None = None,
) -> Path:
    path = _custom_path(profiles_dir, slug)
    if not PLAIN_NAME.fullmatch(lens_name):
        raise ValueError(
            f"lens name {lens_name!r} must be lowercase letters, digits and underscores"
        )
    _refuse_built_in(path)
    old = _read(path) if path.exists() else None
    if old and lens_name in old.lenses:
        lens = lens.in_place_of(old.lenses[lens_name])
    profile = Profile(
        name=name or (old.name if old else slug),
        maker=old.maker if old else "custom",
        max_zoom=max_zoom or (old.max_zoom if old else None),
        lenses={**(old.lenses if old else {}), lens_name: lens},
    )
    return _write_profile(path, profile)


def save_mode(profiles_dir: Path, slug: str, lens_name: str, name: str, mode: Mode) -> Path:
    path = _custom_path(profiles_dir, slug)
    _refuse_built_in(path)
    lens = load_lens(profiles_dir, slug, lens_name).with_mode(name, mode)
    profile = load_profile(profiles_dir, slug)
    lenses = {**profile.lenses, lens_name: lens}
    # a copied model would skip the checks on its zoom
    return _write_profile(path, Profile.model_validate({**dict(profile), "lenses": lenses}))


def copy_profile(profiles_dir: Path, slug: str, new_slug: str) -> Path:
    path = _custom_path(profiles_dir, new_slug)
    if new_slug in find_files(BUILTIN_DIR, path.parent):
        raise ValueError(f"the profile {new_slug!r} already exists, pick another name")
    return _write_profile(path, load_profile(profiles_dir, slug))


def _custom_path(profiles_dir: Path, slug: str) -> Path:
    if not PLAIN_NAME.fullmatch(slug):
        raise ValueError(f"slug {slug!r} must be lowercase letters, digits and underscores")
    return profiles_dir / CUSTOM_DIR / f"{slug}.json"


def _refuse_built_in(path: Path) -> None:
    if (BUILTIN_DIR / path.name).exists() and not path.exists():
        raise ValueError(
            f"{path.stem!r} is a built in profile; copy it with copy_profile and change the copy"
        )


def _write_profile(path: Path, profile: Profile) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(profile.model_dump_json(indent=2, exclude_defaults=True), encoding="utf-8")
    return path
