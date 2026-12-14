import math
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, Literal, Self, cast

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Discriminator,
    Tag,
    model_validator,
)

from syren import profiles
from syren.profiles import Positive
from syren.tools import Mm, Px

OPTICS = {"focal_length_mm", "sensor_width_mm", "resolution_px"}
NAMES = {"profile", "lens", "mode", "zoom", "digital_zoom"}


class OwnOptics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    focal_length_mm: Mm | None = None
    sensor_width_mm: Mm | None = None
    resolution_px: tuple[Px, Px] | None = None


class ProfileOptics(OwnOptics):
    profile: str
    lens: str = "main"
    mode: str | None = None

    @model_validator(mode="after")
    def _one_sensor(self) -> Self:
        if self.mode is not None and self.sensor_width_mm is not None:
            raise ValueError("a mode has its own sensor, so leave out sensor_width_mm or the mode")
        return self


class ZoomOptics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    profile: str
    zoom: Positive
    resolution_px: tuple[Px, Px] | None = None

    @model_validator(mode="before")
    @classmethod
    def _picks_the_lens(cls, data: object) -> object:
        spare = given_keys(data) & {"lens", "mode", "focal_length_mm", "sensor_width_mm"}
        if spare:
            raise ValueError(f"zoom picks the lens itself, so leave out {', '.join(sorted(spare))}")
        return data


class FullFrameOptics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    focal_length_mm: Mm
    sensor_width_mm: Mm = 36
    resolution_px: tuple[Px, Px] = (6000, 4000)


def given_keys(value: object) -> set[str]:
    if not isinstance(value, dict | BaseModel):
        return set()
    return {key for key, item in dict(cast("Any", value)).items() if item is not None}


def _optics_form(value: object) -> str | None:
    keys = given_keys(value)
    if "profile" in keys:
        return "zoom" if "zoom" in keys else "profile"
    return "own" if keys and keys.isdisjoint(NAMES) else None


_BY_FORM = Discriminator(
    _optics_form,
    custom_error_type="optics_form",
    custom_error_message="optics takes a profile with an optional lens and mode or with a zoom, "
    "or own values such as focal_length_mm; a lens, mode or zoom needs its profile",
)
_Profile = Annotated[ProfileOptics, Tag("profile")] | Annotated[ZoomOptics, Tag("zoom")]
Optics = Annotated[_Profile | Annotated[OwnOptics, Tag("own")], _BY_FORM]
NewOptics = Annotated[_Profile | Annotated[FullFrameOptics, Tag("own")], _BY_FORM]


class AspectCrop(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    aspect_ratio: Positive | tuple[Positive, Positive]


class SizeCrop(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    size_px: tuple[Px, Px]


def _one_way(value: object) -> object:
    if isinstance(value, dict) and "aspect_ratio" in value and "size_px" in value:
        raise ValueError("crop takes aspect_ratio or size_px, not both")
    return cast("object", value)


Crop = Annotated[AspectCrop | SizeCrop | Literal["none"], BeforeValidator(_one_way)]


class Frame(BaseModel):
    model_config = ConfigDict(frozen=True)

    sensor_width_mm: float
    resolution_px: tuple[int, int]
    portrait: bool = False
    crop: AspectCrop | SizeCrop | None = None
    detail_width_px: int | None = None


class Camera(BaseModel):
    model_config = ConfigDict(frozen=True)

    focal_length_mm: float
    f_number: float | None = None
    frame: Frame
    profile: str | None = None
    lens: str | None = None
    mode: str | None = None
    zoom: float | None = None
    digital_zoom: float | None = None

    @property
    def names(self) -> dict[str, Any]:
        return self.model_dump(include=NAMES, exclude_none=True)


def with_profile(
    profiles_dir: Path,
    optics: OwnOptics | ProfileOptics | ZoomOptics | FullFrameOptics,
    f_number: float | None = None,
) -> dict[str, Any]:
    own = optics.model_dump(include=OPTICS, exclude_none=True)
    if not isinstance(optics, ProfileOptics | ZoomOptics):
        return own
    names = optics.model_dump(include=NAMES, exclude_none=True)
    if isinstance(optics, ZoomOptics):
        step = profiles.zoom_step(profiles_dir, optics.profile, optics.zoom)
        names |= step.names() | {"digital_zoom": optics.zoom / step.zoom_from}
    lens = profiles.load_lens(profiles_dir, optics.profile, names["lens"], names.get("mode"))
    focal = lens.focal_at(own.get("focal_length_mm"))
    real: dict[str, Any] = {
        "focal_length_mm": focal,
        "sensor_width_mm": lens.sensor_sizes()["sensor_width_mm"] / names.get("digital_zoom", 1),
        "resolution_px": lens.resolution_px,
    }
    fields = real | {"f_number": f_number or lens.widest_at(focal)} | own
    if _is_still(real, names, own):
        whole = profiles.load_lens(profiles_dir, optics.profile, names["lens"])
        fields |= names | {"detail_width_px": whole.detail_width_px(fields["sensor_width_mm"])}
    return fields


def keep_zoom_lens(profiles_dir: Path, given: dict[str, Any], camera: Camera) -> dict[str, Any]:
    if "focal_length_mm" not in given or "lens" in given:
        return given
    if camera.profile is None or camera.lens is None:
        return given
    try:
        lens = profiles.load_lens(profiles_dir, camera.profile, camera.lens, camera.mode)
    except ValueError:
        # without its profile the camera only loses the name of the lens
        return given
    real = {**camera.frame.model_dump(), "focal_length_mm": given["focal_length_mm"]}
    if lens.range is None or not _is_still(real, camera.names, given):
        return given
    focal = lens.focal_at(given["focal_length_mm"])
    fields = given | camera.names | {"detail_width_px": camera.frame.detail_width_px}
    if "f_number" not in given:
        fields["f_number"] = max(lens.widest_at(focal), camera.f_number or 0)
    return fields


def needs_frame(given: Mapping[str, Any]) -> bool:
    return not given.keys().isdisjoint(OPTICS | {"portrait", "crop"})


def reframe(given: Mapping[str, Any], camera: Camera) -> tuple[dict[str, Any], Camera]:
    fields = dict(given)
    camera = camera.model_copy(update={"f_number": fields.get("f_number", camera.f_number)})
    if not needs_frame(fields):
        return fields, camera
    names = {key: fields[key] for key in NAMES if key in fields}
    detail = fields.pop("detail_width_px", None)
    real = {"focal_length_mm": camera.focal_length_mm, **camera.frame.model_dump()}
    if not names and camera.lens is not None and _is_still(real, camera.names, fields):
        names, detail = camera.names, camera.frame.detail_width_px
    crop = fields.pop("crop", camera.frame.crop)
    frame = Frame(
        sensor_width_mm=fields.get("sensor_width_mm", camera.frame.sensor_width_mm),
        resolution_px=fields.get("resolution_px", camera.frame.resolution_px),
        portrait=fields.pop("portrait", camera.frame.portrait),
        crop=None if crop == "none" else crop,
        detail_width_px=detail,
    )
    focal = fields.get("focal_length_mm", camera.focal_length_mm)
    camera = Camera(focal_length_mm=focal, f_number=camera.f_number, frame=frame, **names)
    fields["sensor_width_mm"], fields["resolution_px"] = cropped(
        _turn_if_portrait(frame), camera.names
    )
    if frame.portrait or frame.crop is not None or detail is not None:
        fields["frame"] = frame.model_dump(mode="json")
    return fields | names, camera


def _describe_image(names: Mapping[str, Any]) -> str:
    if "lens" not in names:
        return "the image"
    mode = f" {names['mode']}" if "mode" in names else ""
    return f"the {names['lens']!r}{mode} image"


def _is_still(real: Mapping[str, Any], names: Mapping[str, Any], given: Mapping[str, Any]) -> bool:
    for key in ("focal_length_mm", "sensor_width_mm"):
        if not math.isclose(given.get(key, real[key]), real[key], rel_tol=1e-4):
            return False
    full = real["resolution_px"]
    size = given.get("resolution_px", full)
    if not _same_shape(size, full):
        fix = (
            f"for an upright image give resolution_px [{size[1]}, {size[0]}] with portrait=true"
            if _same_shape(size[::-1], full)
            else f"keep that shape and cut the image with "
            f'crop={{"aspect_ratio": [{size[0]}, {size[1]}]}}'
        )
        raise ValueError(
            f"resolution_px {size[0]} x {size[1]} is not the shape of {_describe_image(names)}, "
            f"{full[0]} x {full[1]}; {fix}"
        )
    return True


def _same_shape(one: tuple[int, int], other: tuple[int, int]) -> bool:
    (width, height), (full_width, full_height) = sorted((one, other))
    off = min(
        abs(height - width * full_height / full_width),
        abs(width - height * full_width / full_height),
    )
    return off <= 1


def _turn_if_portrait(frame: Frame) -> Frame:
    width, height = frame.resolution_px
    if not frame.portrait or height >= width:
        return frame
    turned = {
        "sensor_width_mm": frame.sensor_width_mm * height / width,
        "resolution_px": (height, width),
    }
    return frame.model_copy(update=turned)


def cropped(frame: Frame, names: Mapping[str, Any] | None = None) -> tuple[float, tuple[int, int]]:
    width, height = frame.resolution_px
    if frame.crop is None:
        return frame.sensor_width_mm, (width, height)
    if isinstance(frame.crop, SizeCrop):
        size = frame.crop.size_px
        if size[0] > width or size[1] > height:
            raise ValueError(
                f"the crop {size[0]} x {size[1]} is larger than "
                f"{_describe_image(names or {})}, {width} x {height}; "
                'give a smaller size_px, use aspect_ratio, or remove it with crop="none"'
            )
    else:
        size = _largest(frame.crop.aspect_ratio, width, height)
    return frame.sensor_width_mm * size[0] / width, size


def _largest(shape: float | tuple[float, float], width: int, height: int) -> tuple[int, int]:
    ratio = shape[0] / shape[1] if isinstance(shape, tuple) else shape
    size = (
        (width, round(width / ratio))
        if ratio >= width / height
        else (round(height * ratio), height)
    )
    if 0 in size:
        raise ValueError(f"the aspect ratio {ratio:g} leaves no pixels of {width} x {height}")
    return size
