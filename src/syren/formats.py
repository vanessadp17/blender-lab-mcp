from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum


class ImageFormat(StrEnum):
    PNG = "png"
    JPEG = "jpeg"


@dataclass(frozen=True)
class FormatSpec:
    blender_format: str
    extension: str
    options: Mapping[str, tuple[int, int]] = field(default_factory=dict[str, tuple[int, int]])


FORMATS: dict[ImageFormat, FormatSpec] = {
    ImageFormat.PNG: FormatSpec("PNG", ".png"),
    ImageFormat.JPEG: FormatSpec("JPEG", ".jpg", {"quality": (1, 100)}),
}


def format_settings(image_format: ImageFormat, options: Mapping[str, int | None]) -> dict[str, int]:
    allowed = FORMATS[image_format].options
    settings: dict[str, int] = {}
    for name, value in options.items():
        if value is None:
            continue
        if name not in allowed:
            raise ValueError(f"{image_format.value} does not take {name}")
        low, high = allowed[name]
        if not low <= value <= high:
            raise ValueError(f"{name} must be between {low} and {high}")
        settings[name] = value
    return settings
