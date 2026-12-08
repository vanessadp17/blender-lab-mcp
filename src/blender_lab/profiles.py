import math
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator

FULL_FRAME_DIAGONAL_MM = 43.267
EQUIVALENT_TOLERANCE = 0.05
CUSTOM_DIR = "custom"

Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]


def equivalent_focal_mm(
    focal_length_mm: float, sensor_width_mm: float, resolution_px: tuple[int, int]
) -> float:
    width_px, height_px = resolution_px
    diagonal = sensor_width_mm * math.hypot(width_px, height_px) / width_px
    return focal_length_mm * FULL_FRAME_DIAGONAL_MM / diagonal


class Lens(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    focal_length_mm: Positive
    equivalent_focal_mm: Positive
    sensor_width_mm: Positive
    resolution_px: tuple[PositiveInt, PositiveInt]
    f_number: Positive
    sensor_width_from: Literal["exif", "pixel_pitch", "typed"]
    source: str = Field(min_length=1)

    @model_validator(mode="after")
    def _equivalent_matches_the_sensor(self) -> "Lens":
        derived = equivalent_focal_mm(
            self.focal_length_mm, self.sensor_width_mm, self.resolution_px
        )
        if (
            abs(derived - self.equivalent_focal_mm)
            > EQUIVALENT_TOLERANCE * self.equivalent_focal_mm
        ):
            raise ValueError(
                f"equivalent focal length {self.equivalent_focal_mm} mm does not match the "
                f"sensor, which gives {derived:.1f} mm"
            )
        return self


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    maker: str = Field(min_length=1)
    lenses: dict[str, Lens] = Field(min_length=1)


def _files(profiles_dir: Path) -> dict[str, tuple[Path, bool]]:
    found: dict[str, tuple[Path, bool]] = {}
    for folder, custom in ((profiles_dir / CUSTOM_DIR, True), (profiles_dir, False)):
        if folder.is_dir():
            found.update({p.stem: (p, custom) for p in sorted(folder.glob("*.json"))})
    return found


def load_profile(profiles_dir: Path, slug: str) -> Profile:
    files = _files(profiles_dir)
    if slug not in files:
        raise ValueError(f"unknown profile {slug!r}; available: {', '.join(sorted(files))}")
    return Profile.model_validate_json(files[slug][0].read_text(encoding="utf-8"))


def list_profiles(profiles_dir: Path) -> list[dict[str, Any]]:
    listed = []
    for slug, (path, custom) in sorted(_files(profiles_dir).items()):
        profile = Profile.model_validate_json(path.read_text(encoding="utf-8"))
        listed.append(
            {
                "slug": slug,
                "name": profile.name,
                "maker": profile.maker,
                "custom": custom,
                "lenses": list(profile.lenses),
            }
        )
    return listed
