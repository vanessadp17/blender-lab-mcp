from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, Literal, cast

from pydantic import BaseModel, BeforeValidator, ConfigDict

from syren import profiles
from syren.profiles import Positive
from syren.tools import Px

SENSOR = {"sensor_width_mm", "resolution_px"}
OPTICS = SENSOR | {"focal_length_mm"}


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
    crop: AspectCrop | SizeCrop | None = None


class Camera(BaseModel):
    model_config = ConfigDict(frozen=True)

    frame: Frame
    profile: str | None = None
    lens: str | None = None


def with_profile(profiles_dir: Path, given: Mapping[str, Any]) -> dict[str, Any]:
    if "profile" not in given:
        return dict(given)
    lens = given.get("lens", "main")
    chosen = profiles.load_lens(profiles_dir, given["profile"], lens)
    return chosen.model_dump(include=OPTICS | {"f_number"}) | dict(given) | {"lens": lens}


def needs_frame(given: Mapping[str, Any]) -> bool:
    return not given.keys().isdisjoint(SENSOR | {"crop"})


def reframe(given: Mapping[str, Any], camera: Camera) -> tuple[dict[str, Any], Camera]:
    fields = dict(given)
    if not fields.keys().isdisjoint(OPTICS):
        # other optics without a profile are no longer that lens
        names = {"profile": fields.get("profile"), "lens": fields.get("lens")}
        camera = camera.model_copy(update=names)
    if not needs_frame(fields):
        return fields, camera
    crop = fields.pop("crop", camera.frame.crop)
    frame = Frame(
        sensor_width_mm=fields.get("sensor_width_mm", camera.frame.sensor_width_mm),
        resolution_px=fields.get("resolution_px", camera.frame.resolution_px),
        crop=None if crop == "none" else crop,
    )
    fields["sensor_width_mm"], fields["resolution_px"] = cropped(frame, camera.lens)
    fields |= camera.model_dump(include={"profile", "lens"}, exclude_none=True)
    if frame.crop is not None:
        fields["frame"] = frame.model_dump(mode="json")
    return fields, camera.model_copy(update={"frame": frame})


def cropped(frame: Frame, lens: str | None = None) -> tuple[float, tuple[int, int]]:
    width, height = frame.resolution_px
    if frame.crop is None:
        return frame.sensor_width_mm, (width, height)
    if isinstance(frame.crop, SizeCrop):
        size = frame.crop.size_px
        if size[0] > width or size[1] > height:
            image = f"the {lens!r} image" if lens else "the image"
            raise ValueError(
                f"the crop {size[0]} x {size[1]} is larger than {image}, {width} x {height}; "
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
