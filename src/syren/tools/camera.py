from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from syren import profiles
from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_change
from syren.shots import Name, Point, Shot, apply_pose, shot_pose
from syren.tools import Mm, Pct, Px, check_close

INSTRUCTIONS = """\
create_camera adds a camera with real optics (focal length and sensor width in millimetres) and
aims it at an object or a point. frame_offset_pct places the target in the image as a percent of
the half frame from its centre: (0, 0) is centred, (70, 50) is right of centre and above it, and
100 is an edge. It returns whether the whole object is inside the frame.
edit_camera changes an existing camera and keeps the change: where it stands, what it looks at, its
lens or its focus. It gives only what changes and reports the new framing."""


def _resolve_optics(
    profiles_dir: Path,
    profile: str | None,
    lens: str,
    focal: float | None,
    sensor: float | None,
    resolution_px: tuple[int, int] | None,
    f_number: float | None,
) -> tuple[float, float, tuple[int, int], float | None, dict[str, Any]]:
    resolution = None if resolution_px is None else (resolution_px[0], resolution_px[1])
    extra: dict[str, Any] = {}
    if profile is not None:
        device = profiles.load_profile(profiles_dir, profile)
        if lens not in device.lenses:
            raise ValueError(
                f"profile {profile!r} has no lens {lens!r}; it has {', '.join(device.lenses)}"
            )
        chosen = device.lenses[lens]
        focal = chosen.focal_length_mm if focal is None else focal
        sensor = chosen.sensor_width_mm if sensor is None else sensor
        resolution = chosen.resolution_px if resolution is None else resolution
        f_number = chosen.f_number if f_number is None else f_number
        extra = {"profile": profile, "lens": lens}
    if focal is None or sensor is None or resolution is None:
        raise ValueError("give a profile, or focal_length_mm, sensor_width_mm and resolution_px")
    if f_number is not None:
        extra["f_number"] = f_number
    return focal, sensor, resolution, f_number, extra


def _verify_camera(
    info: dict[str, Any], wanted: list[float], frame_offset_pct: tuple[float, float]
) -> None:
    optics = [info["focal_length_mm"], info["sensor_width_mm"], *info["resolution_px"]]
    check_close(optics, wanted, f"blender reports optics {optics} but {wanted} was requested")
    landed = info["frame_offset_pct"]
    check_close(
        landed,
        frame_offset_pct,
        f"the target landed at {landed} % but {list(frame_offset_pct)} %",
        rel_tol=1e-9,
        abs_tol=0.01,
    )


def register(server: FastMCP, client: BlenderClient, profiles_dir: Path) -> None:
    @server.tool()
    def create_camera(
        name: str,
        location_mm: tuple[float, float, float] = (0, 0, 0),
        target_name: str | None = None,
        look_at_mm: tuple[float, float, float] | None = None,
        frame_offset_pct: tuple[Pct, Pct] = (0, 0),
        profile: str | None = None,
        lens: str = "main",
        focal_length_mm: Mm | None = None,
        sensor_width_mm: Mm | None = None,
        resolution_px: tuple[Px, Px] | None = None,
        f_number: Mm | None = None,
        focus_mm: Mm | None = None,
        parent_name: Name | None = None,
    ) -> dict[str, Any]:
        """Create a camera at location_mm with real optics and aim it at a target, level.

        Aim at the bounding box centre of target_name or at the world point look_at_mm, exactly
        one of them. The target lands frame_offset_pct (x, y) from the image centre, as a percent
        of the half frame: x positive is right, y positive is up. The result reports where the
        target landed and, for an object, whether all of it is in the frame. The camera becomes
        the scene camera.

        Optics come from a device profile and its lens (see list_profiles), or from
        focal_length_mm, sensor_width_mm and resolution_px (width, height); explicit values
        override the profile. f_number sets the depth of field, focused on the target or at
        focus_mm. parent_name mounts the camera on that object, such as a rig; location_mm stays
        a world position, so the camera does not move, and it follows the parent afterwards.
        """
        if (target_name is None) == (look_at_mm is None):
            raise ValueError("aim at exactly one of target_name and look_at_mm")
        focal, sensor, resolution, f_number, extra = _resolve_optics(
            profiles_dir, profile, lens, focal_length_mm, sensor_width_mm, resolution_px, f_number
        )
        if focus_mm is not None:
            extra["focus_mm"] = focus_mm
        if parent_name is not None:
            extra["parent_name"] = parent_name
        aim = {"target_name": target_name} if look_at_mm is None else {"look_at_mm": look_at_mm}
        code = build_change(
            "syren.blender_side.camera",
            "create_camera",
            name=name,
            location_mm=tuple(location_mm),
            focal_length_mm=focal,
            sensor_width_mm=sensor,
            resolution_px=resolution,
            frame_offset_pct=tuple(frame_offset_pct),
            **aim,
            **extra,
        )
        info = client.execute(code).result
        _verify_camera(info, [focal, sensor, *resolution], frame_offset_pct)
        return info

    @server.tool()
    def edit_camera(
        name: Name,
        location_mm: Point | None = None,
        target_name: Name | None = None,
        look_at_mm: Point | None = None,
        frame_offset_pct: tuple[Pct, Pct] | None = None,
        rotation_deg: Point | None = None,
        profile: Name | None = None,
        lens: Name | None = None,
        focal_length_mm: Mm | None = None,
        sensor_width_mm: Mm | None = None,
        resolution_px: tuple[Px, Px] | None = None,
        f_number: Mm | None = None,
        focus_mm: Mm | None = None,
        parent_name: str | None = None,
    ) -> dict[str, Any]:
        """Change an existing camera and keep the change. Anything left out stays as it is.

        location_mm moves it. target_name or look_at_mm with frame_offset_pct aim it as in
        create_camera, and a camera that keeps its target is aimed at it again after a move.
        rotation_deg instead sets its XYZ Euler angles in degrees, where x is 90 for a level view
        and z is the heading, and drops its target. profile and lens, or focal_length_mm,
        sensor_width_mm and resolution_px, change its optics. f_number and focus_mm set the depth
        of field, focused on the target unless focus_mm is given. parent_name mounts it on that
        object, or takes it off its parent when empty; the camera keeps its place in the world,
        and location_mm and rotation_deg are world values. The result reports where the target
        landed and whether all of it is in the frame.
        """
        shot = Shot(
            camera_name=name,
            location_mm=location_mm,
            target_name=target_name,
            look_at_mm=look_at_mm,
            frame_offset_pct=frame_offset_pct,
            rotation_deg=rotation_deg,
            profile=profile,
            lens=lens,
            focal_length_mm=focal_length_mm,
            sensor_width_mm=sensor_width_mm,
            resolution_px=resolution_px,
            f_number=f_number,
            focus_mm=focus_mm,
            parent_name=parent_name,
        )
        pose = shot_pose(profiles_dir, shot)
        if len(pose) == 1:
            raise ValueError("give something to change")
        return apply_pose(client, pose, {})
