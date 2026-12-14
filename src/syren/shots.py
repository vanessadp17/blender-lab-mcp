import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Annotated, Any, cast

from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag

from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_call, build_change
from syren.config import Settings
from syren.dataset.dataset import check_split, choose_split
from syren.optics import (
    Camera,
    Crop,
    Optics,
    given_keys,
    keep_zoom_lens,
    needs_frame,
    reframe,
    with_profile,
)
from syren.rendering import OpenDataset, RenderOptions, render_image, render_into_dataset
from syren.tools import Mm, Pct, check_close

CAMERA = "syren.blender_side.camera"
PROJECT = "syren.blender_side.project"
Finite = Annotated[float, Field(allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1)]
Point = tuple[Finite, Finite, Finite]
MAX_ORBIT = 1000
FULL_TURN = 360
AIMS = {"target_name", "look_at_mm", "frame_offset_pct", "rotation_deg"}
CHECKED = {
    "location_mm": 1e-3,
    "focal_length_mm": 1e-3,
    "sensor_width_mm": 1e-3,
    "resolution_px": 0,
    "frame_offset_pct": 0.01,
}


class TargetAim(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    target_name: Name
    frame_offset_pct: tuple[Pct, Pct] | None = None


class PointAim(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    look_at_mm: Point
    frame_offset_pct: tuple[Pct, Pct] | None = None


class OffsetAim(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    frame_offset_pct: tuple[Pct, Pct]


class RotationAim(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rotation_deg: Point


def _aim_form(value: object) -> str | None:
    keys = given_keys(value)
    forms = keys & (AIMS - {"frame_offset_pct"})
    if "frame_offset_pct" in keys and (not forms or "rotation_deg" in forms):
        forms.add("frame_offset_pct")
    return forms.pop() if len(forms) == 1 else None


_Target = Annotated[TargetAim, Tag("target_name")] | Annotated[PointAim, Tag("look_at_mm")]
NewAim = Annotated[
    _Target,
    Discriminator(
        _aim_form,
        custom_error_type="aim_form",
        custom_error_message="aim takes target_name or look_at_mm, not both, with an optional "
        "frame_offset_pct",
    ),
]
Aim = Annotated[
    _Target
    | Annotated[OffsetAim, Tag("frame_offset_pct")]
    | Annotated[RotationAim, Tag("rotation_deg")],
    Discriminator(
        _aim_form,
        custom_error_type="aim_form",
        custom_error_message="aim takes one of target_name or look_at_mm, each with an optional "
        "frame_offset_pct, or frame_offset_pct alone, or rotation_deg alone",
    ),
]


class Shot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    camera_name: Name
    location_mm: Point | None = None
    aim: Aim | None = None
    optics: Optics | None = None
    portrait: bool | None = None
    crop: Crop | None = None
    f_number: Mm | None = None
    focus_mm: Mm | None = None
    parent_name: str | None = None
    split: Name | None = None


@dataclass(frozen=True)
class Circle:
    centre_mm: Sequence[float]
    distance_mm: float
    height_mm: float
    count: int
    start_deg: float = 0
    span_deg: float = FULL_TURN


def orbit(
    camera_name: str,
    circle: Circle,
    aim: TargetAim | PointAim,
    shared: Mapping[str, Any] | None = None,
) -> list[Shot]:
    _check_circle(circle)
    # a full circle would repeat its first view at its end, an arc includes both ends
    gaps = circle.count if circle.span_deg == FULL_TURN else max(circle.count - 1, 1)
    centre, distance = circle.centre_mm, circle.distance_mm
    shots: list[Shot] = []
    for index in range(circle.count):
        angle = math.radians(circle.start_deg + index * circle.span_deg / gaps)
        location = (
            round(centre[0] + distance * math.sin(angle), 3),
            round(centre[1] - distance * math.cos(angle), 3),
            round(circle.height_mm, 3),
        )
        fields: dict[str, Any] = {**(shared or {}), "aim": aim, "location_mm": location}
        shots.append(Shot.model_validate({"camera_name": camera_name, **fields}))
    return shots


def _check_circle(circle: Circle) -> None:
    if not 1 <= circle.count <= MAX_ORBIT:
        raise ValueError(f"count must be from 1 to {MAX_ORBIT}, not {circle.count}")
    if not 0 < circle.span_deg <= FULL_TURN:
        raise ValueError(f"span_deg must be more than 0 and at most 360, not {circle.span_deg}")
    if not circle.distance_mm > 0:
        raise ValueError(f"distance_mm must be more than 0, not {circle.distance_mm}")


def render_shot_list(
    client: BlenderClient,
    settings: Settings,
    shots: Sequence[Shot],
    options: RenderOptions,
    dataset: OpenDataset | None = None,
    split: str | None = None,
) -> list[dict[str, Any]]:
    poses = [shot_pose(settings.profiles_dir, shot) for shot in shots]
    splits = _splits(shots, split, dataset)
    _check_splits(dataset, splits)
    poses = _framed(settings.profiles_dir, shots, poses, read_cameras(client, shots))
    start = _project(client)
    saved: dict[str, Any] = {}
    done: list[dict[str, Any]] = []
    failure: str | None = None
    unrestored: str | None = None
    try:
        for number, (shot, pose, shot_split) in enumerate(
            zip(shots, poses, splits, strict=True), 1
        ):
            try:
                _same_project(client, start)
                posed = apply_pose(client, pose, saved)
                shot_options = replace(options, camera_name=shot.camera_name)
                render = _render(client, settings, shot_options, dataset, shot_split)
            except Exception as exc:
                failure = _failure(number, shots, exc, done)
                break
            done.append({"camera": posed, "render": render})
    finally:
        unrestored = _restore(client, settings, saved, start)
    problems = [problem for problem in (failure, unrestored) if problem]
    if problems:
        raise ValueError("\n".join(problems))
    return done


def _project(client: BlenderClient) -> tuple[str | None, str | None]:
    opened = client.execute(build_call(PROJECT, "current_project")).result
    return opened["name"], opened["path"]


def _same_project(client: BlenderClient, start: tuple[str | None, str | None]) -> None:
    now = _project(client)
    if now != start:
        raise ValueError(
            f"the open project changed from {start[0] or 'untitled'} to {now[0] or 'untitled'}"
        )


def _restore(
    client: BlenderClient,
    settings: Settings,
    saved: dict[str, Any],
    start: tuple[str | None, str | None],
) -> str | None:
    if not saved:
        return None
    try:
        _same_project(client, start)
    except ValueError as exc:
        return f"{exc}, so the cameras were not put back"
    for name, state in saved.items():
        client.execute(
            build_change(CAMERA, "restore_camera", name=name, state=state),
            timeout=settings.render_timeout,
        )
    return None


def shot_pose(profiles_dir: Path, shot: Shot) -> dict[str, Any]:
    nested = {"aim", "optics", "crop"}
    fields = shot.model_dump(exclude_none=True, exclude={"camera_name", "split", *nested})
    if shot.optics is not None:
        fields = with_profile(profiles_dir, shot.optics, shot.f_number) | fields
    if shot.aim is not None:
        fields |= shot.aim.model_dump(exclude_none=True)
    if shot.crop is not None:
        fields["crop"] = shot.crop
    return {"name": shot.camera_name, **fields}


def _framed(
    profiles_dir: Path,
    shots: Sequence[Shot],
    poses: list[dict[str, Any]],
    cameras: dict[str, Camera],
) -> list[dict[str, Any]]:
    framed: list[dict[str, Any]] = []
    for number, (shot, pose) in enumerate(zip(shots, poses, strict=True), 1):
        name = shot.camera_name
        try:
            # a shot starts from the camera as the shot before left it
            zoomed = keep_zoom_lens(profiles_dir, pose, cameras[name])
            fields, cameras[name] = reframe(zoomed, cameras[name])
        except ValueError as exc:
            raise ValueError(f"shot {number} of {len(shots)} (camera {name!r}): {exc}") from exc
        framed.append(fields)
    return framed


def edit_pose(client: BlenderClient, profiles_dir: Path, shot: Shot) -> dict[str, Any]:
    pose = shot_pose(profiles_dir, shot)
    if needs_frame(pose):
        camera = read_cameras(client, [shot])[shot.camera_name]
        pose, _ = reframe(keep_zoom_lens(profiles_dir, pose, camera), camera)
    return pose


def _splits(
    shots: Sequence[Shot], split: str | None, dataset: OpenDataset | None
) -> list[str | None]:
    missing = sum(1 for shot in shots if shot.split is None)
    if split is None and dataset is not None and missing:
        # views of one list look alike, so they share a split
        split = choose_split(dataset.target, dataset.rules, missing)
    return [shot.split or split for shot in shots]


def _check_splits(dataset: OpenDataset | None, splits: list[str | None]) -> None:
    if dataset is None:
        if any(splits):
            raise ValueError("a split needs a dataset")
        return
    for split in splits:
        check_split(dataset.rules, split)


def read_cameras(client: BlenderClient, shots: Sequence[Shot]) -> dict[str, Camera]:
    cameras = list(dict.fromkeys(shot.camera_name for shot in shots))
    aims = (shot.aim for shot in shots)
    targets = list(dict.fromkeys(aim.target_name for aim in aims if isinstance(aim, TargetAim)))
    mounts = ((shot.camera_name, shot.parent_name) for shot in shots if shot.parent_name)
    parents = [list(pair) for pair in dict.fromkeys(mounts)]
    code = build_call(CAMERA, "check_cameras", cameras=cameras, targets=targets, parents=parents)
    checked = client.execute(code).result
    if checked["problems"]:
        raise ValueError("\n".join(checked["problems"]))
    return {name: Camera.model_validate(read) for name, read in checked["cameras"].items()}


def apply_pose(client: BlenderClient, pose: dict[str, Any], saved: dict[str, Any]) -> Any:
    posed = client.execute(build_change(CAMERA, "pose_camera", **pose)).result
    saved.setdefault(pose["name"], posed.pop("previous"))
    for key, tolerance in CHECKED.items():
        if key in pose:
            wanted, got = _numbers(pose[key]), _numbers(posed[key])
            message = f"camera {pose['name']!r} reports {key} {got} but {wanted} was asked for"
            check_close(got, wanted, message, abs_tol=tolerance)
    return posed


def _numbers(value: Any) -> list[float]:
    items = cast("Sequence[float]", value) if isinstance(value, list | tuple) else [value]
    return [float(item) for item in items]


def _render(
    client: BlenderClient,
    settings: Settings,
    options: RenderOptions,
    dataset: OpenDataset | None,
    split: str | None,
) -> dict[str, Any]:
    if dataset is None:
        return render_image(client, settings.out_dir, options, settings.render_timeout)
    return render_into_dataset(client, dataset, options, settings.render_timeout, split)


def _failure(number: int, shots: Sequence[Shot], exc: Exception, done: list[dict[str, Any]]) -> str:
    camera = shots[number - 1].camera_name
    head = f"shot {number} of {len(shots)} (camera {camera!r}) failed: {exc}"
    if not done:
        return f"{head}\nno shot was rendered"
    kept = (
        f"shot {index}: {shot['render'].get('image_path') or shot['render'].get('name')}"
        for index, shot in enumerate(done, 1)
    )
    return f"{head}\nthe shots before it were kept: {', '.join(kept)}"
