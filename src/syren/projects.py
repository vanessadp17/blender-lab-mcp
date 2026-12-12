import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict

MANIFEST = "manifest.json"
NAME = re.compile(r"[A-Za-z0-9_-]+(?: [A-Za-z0-9_-]+)*")
MAX_NAME = 64


class Manifest(BaseModel):
    model_config = ConfigDict(extra="allow")

    version: Literal[1] = 1
    name: str
    created: AwareDatetime
    units: Literal["mm"] = "mm"
    blender_version: str
    default_profile: str | None = None


def check_name(kind: str, name: str) -> None:
    if len(name) > MAX_NAME or not NAME.fullmatch(name):
        raise ValueError(
            f"{kind} name {name!r} must be letters, digits, dashes, underscores and single "
            f"spaces, at most {MAX_NAME} characters"
        )


def load_manifest(blend: Path) -> Manifest | None:
    path = _manifest_path(blend)
    if path is None or not path.is_file():
        return None
    try:
        return Manifest.model_validate_json(path.read_bytes())
    except ValueError as exc:
        raise ValueError(f"{path} cannot be read and was left as it is: {exc}") from exc


def record_save(
    blend: Path,
    blender_version: str,
    default_profile: str | None = None,
    copied_from: Path | None = None,
) -> Manifest | None:
    path = _manifest_path(blend)
    if path is None:
        return None
    manifest = load_manifest(blend)
    if manifest is None:
        source = load_manifest(copied_from) if copied_from else None
        manifest = Manifest(
            name=blend.stem,
            created=datetime.now(UTC),
            blender_version=blender_version,
            default_profile=source.default_profile if source else None,
        )
    manifest.blender_version = blender_version
    manifest.default_profile = default_profile or manifest.default_profile
    partial = path.with_suffix(".json.tmp")
    partial.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    partial.replace(path)
    return manifest


def _manifest_path(blend: Path) -> Path | None:
    # a loose file shares its folder with others, so a manifest there would be ambiguous
    return blend.parent / MANIFEST if blend.parent.name == blend.stem else None
