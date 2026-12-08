import math
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from blender_lab import __version__, profiles
from blender_lab.bridge.client import BlenderClient, BlenderUnavailable
from blender_lab.bridge.snippets import build_call
from blender_lab.config import Settings
from blender_lab.formats import FORMATS, ImageFormat, format_settings

INSTRUCTIONS = """\
Blender Lab builds true-scale scenes in a running Blender and renders them.

Start with blender_status to confirm Blender is reachable.
Blender scene units are metres by default: convert millimetres to metres (divide by 1000)
when writing bpy code yourself, and read sizes back to verify nothing is 10x off.
execute_blender_code runs arbitrary Python inside Blender. Assign a dict to `result` to
return data. Prefer a dedicated tool when one exists.

create_object builds a box or a cylinder at true size from millimetres, with its origin at the
centre of its base, and returns the size read back from Blender.

create_camera adds a camera with real optics (focal length and sensor width in millimetres) and
aims it at an object or a point. frame_offset_pct places the target in the image as a percent of
the half frame from its centre: (0, 0) is centred, (70, 50) is right of centre and above it, and
100 is an edge. It returns whether the whole object is inside the frame.

render_camera renders through a camera and saves the image under out/<project>/ as a numbered
file with a json of the camera pose, optics and aim beside it. Pick the image format, the engine
and the device; cycles on the cpu is the default.

Device profiles give a camera the real lens of a phone. list_profiles shows them, and
create_camera(profile="iphone_15_pro", lens="tele") takes the focal length, sensor, resolution and
aperture from it; explicit arguments override the profile. The aperture sets the depth of field,
focused on the target. profile_from_photo builds your own profile from the EXIF of a jpeg from your
phone, and save_profile stores one from typed values.
"""

HINT = (
    "Start Blender with the Blender Lab MCP add-on enabled and online access on "
    "(default port 9876), or run: blender --background --online-mode --command blender_mcp"
)

Mm = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Pct = Annotated[float, Field(gt=-100, lt=100, allow_inf_nan=False)]
Px = Annotated[int, Field(gt=0)]
ENGINES = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE", "workbench": "BLENDER_WORKBENCH"}


def _check_close(
    actual: Sequence[float],
    expected: Sequence[float],
    message: str,
    rel_tol: float = 1e-4,
    abs_tol: float = 1e-3,
) -> None:
    if not all(
        math.isclose(a, r, rel_tol=rel_tol, abs_tol=abs_tol)
        for a, r in zip(actual, expected, strict=True)
    ):
        raise ValueError(message)


Point = tuple[float, float, float]


def _box_call(
    name: str,
    size_mm: Point | None,
    location_mm: Point,
    diameter_mm: float | None,
    height_mm: float | None,
    extra: dict[str, Any],
) -> tuple[str, list[float]]:
    if size_mm is None or diameter_mm is not None or height_mm is not None:
        raise ValueError("a box takes size_mm and nothing else")
    code = build_call(
        "blender_lab.blender_side.objects",
        "create_box",
        name=name,
        size_mm=tuple(size_mm),
        location_mm=tuple(location_mm),
        **extra,
    )
    return code, list(size_mm)


def _cylinder_call(
    name: str,
    size_mm: Point | None,
    location_mm: Point,
    diameter_mm: float | None,
    height_mm: float | None,
    extra: dict[str, Any],
) -> tuple[str, list[float]]:
    if diameter_mm is None or height_mm is None or size_mm is not None:
        raise ValueError("a cylinder takes diameter_mm and height_mm and nothing else")
    code = build_call(
        "blender_lab.blender_side.objects",
        "create_cylinder",
        name=name,
        diameter_mm=diameter_mm,
        height_mm=height_mm,
        location_mm=tuple(location_mm),
        **extra,
    )
    return code, [diameter_mm, diameter_mm, height_mm]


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
    _check_close(optics, wanted, f"blender reports optics {optics} but {wanted} was requested")
    landed = info["frame_offset_pct"]
    _check_close(
        landed,
        frame_offset_pct,
        f"the target landed at {landed} % but {list(frame_offset_pct)} %",
        rel_tol=1e-9,
        abs_tol=0.01,
    )


def _register_basic_tools(server: FastMCP, client: BlenderClient, settings: Settings) -> None:
    @server.tool()
    def ping() -> dict[str, Any]:
        """Return the server version and the assets and output directories."""
        return {
            "version": __version__,
            "assets_dir": str(settings.assets_dir),
            "out_dir": str(settings.out_dir),
        }

    @server.tool()
    def blender_status() -> dict[str, Any]:
        """Check the connection to Blender and report its version and scene units."""
        try:
            code = build_call("blender_lab.blender_side.probe", "probe")
            return {"connected": True, **client.execute(code).result}
        except BlenderUnavailable as exc:
            return {"connected": False, "error": str(exc), "hint": HINT}

    @server.tool()
    def execute_blender_code(code: str) -> dict[str, Any]:
        """Run Python inside Blender. Assign a dict to `result` to return data."""
        outcome = client.execute(code, strict_json=False)
        return {"result": outcome.result, "stdout": outcome.stdout, "stderr": outcome.stderr}


def _register_object_tools(server: FastMCP, client: BlenderClient) -> None:
    @server.tool()
    def create_object(
        name: str,
        size_mm: tuple[Mm, Mm, Mm] | None = None,
        location_mm: tuple[float, float, float] = (0, 0, 0),
        shape: Literal["box", "cylinder"] = "box",
        diameter_mm: Mm | None = None,
        height_mm: Mm | None = None,
        parent_name: str | None = None,
        label: Annotated[str, Field(min_length=1)] | None = None,
    ) -> dict[str, Any]:
        """Create a box (size_mm x, y, z) or a cylinder (diameter_mm, height_mm) in millimetres.

        The base centre sits at location_mm, in world space. With parent_name the new object is
        parented to that existing object and does not move. label is stored as a custom property.
        """
        extra = {
            key: value
            for key, value in {"parent_name": parent_name, "label": label}.items()
            if value is not None
        }
        if shape == "box":
            code, expected = _box_call(name, size_mm, location_mm, diameter_mm, height_mm, extra)
        else:
            code, expected = _cylinder_call(
                name, size_mm, location_mm, diameter_mm, height_mm, extra
            )
        info = client.execute(code).result
        _check_close(
            info["dimensions_mm"],
            expected,
            f"blender reports {info['dimensions_mm']} mm but {expected} mm was requested",
        )
        return info


def _register_camera_tools(server: FastMCP, client: BlenderClient, profiles_dir: Path) -> None:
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
        focus_mm.
        """
        if (target_name is None) == (look_at_mm is None):
            raise ValueError("aim at exactly one of target_name and look_at_mm")
        focal, sensor, resolution, f_number, extra = _resolve_optics(
            profiles_dir, profile, lens, focal_length_mm, sensor_width_mm, resolution_px, f_number
        )
        if focus_mm is not None:
            extra["focus_mm"] = focus_mm
        aim = {"target_name": target_name} if look_at_mm is None else {"look_at_mm": look_at_mm}
        code = build_call(
            "blender_lab.blender_side.camera",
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


def _register_profile_tools(server: FastMCP, profiles_dir: Path) -> None:
    @server.tool()
    def list_profiles() -> dict[str, Any]:
        """List the device profiles, built in and custom, with the lenses each one has."""
        return {"profiles": profiles.list_profiles(profiles_dir)}

    @server.tool()
    def profile_from_photo(
        path: str,
        profile: str,
        lens: str = "main",
        name: str | None = None,
        source: str | None = None,
    ) -> dict[str, Any]:
        """Save a custom profile lens from the EXIF of a jpeg taken with the real device.

        The photo needs FocalLength, FocalLengthIn35mmFilm and FNumber, which phone cameras write.
        The sensor width is derived from them. The profile is created, or the lens added to it
        when it already exists as a custom profile. Use the ordinary photo, not an HDR export.
        """
        values = profiles.lens_from_exif(Path(path), source)
        saved = profiles.save_profile(profiles_dir, profile, lens, values, name=name)
        return {
            "profile": profile,
            "lens_name": lens,
            "values": values.model_dump(),
            "path": str(saved),
        }

    @server.tool()
    def save_profile(
        profile: str,
        lens: str,
        focal_length_mm: Mm,
        sensor_width_mm: Mm,
        resolution_px: tuple[Px, Px],
        f_number: Mm,
        name: str | None = None,
    ) -> dict[str, Any]:
        """Save a custom profile lens from typed values, in millimetres.

        resolution_px is (width, height). The 35mm equivalent focal length is worked out from the
        sensor. A built in profile name cannot be reused.
        """
        resolution = (resolution_px[0], resolution_px[1])
        values = profiles.Lens(
            focal_length_mm=focal_length_mm,
            equivalent_focal_mm=profiles.equivalent_focal_mm(
                focal_length_mm, sensor_width_mm, resolution
            ),
            sensor_width_mm=sensor_width_mm,
            resolution_px=resolution,
            f_number=f_number,
            sensor_width_from="typed",
            source="typed by hand",
        )
        saved = profiles.save_profile(profiles_dir, profile, lens, values, name=name)
        return {
            "profile": profile,
            "lens_name": lens,
            "values": values.model_dump(),
            "path": str(saved),
        }


def _register_render_tools(server: FastMCP, client: BlenderClient, settings: Settings) -> None:
    @server.tool()
    def render_camera(
        camera_name: str | None = None,
        format: ImageFormat = ImageFormat.PNG,
        engine: Literal["cycles", "eevee", "workbench"] = "cycles",
        samples: Px = 64,
        device: Literal["cpu", "gpu"] = "cpu",
        quality: int | None = None,
    ) -> dict[str, Any]:
        """Render through a camera and save the image with its metadata under out/<project>/.

        Renders the scene camera unless camera_name is given. The image is numbered 0001, 0002 and
        so on, with a json of the same number holding the camera pose in millimetres, its optics,
        pixel intrinsics and the aim. quality (1 to 100) applies to jpeg only. samples applies to
        cycles and eevee, and device to cycles. Blender must run on this machine.
        """
        options = format_settings(format, {"quality": quality})
        spec = FORMATS[format]
        extra = {} if camera_name is None else {"camera_name": camera_name}
        code = build_call(
            "blender_lab.blender_side.render",
            "render_image",
            out_dir=str(settings.out_dir),
            file_format=spec.blender_format,
            extension=spec.extension,
            settings=options,
            engine=ENGINES[engine],
            samples=samples,
            device=device.upper(),
            **extra,
        )
        info = client.execute(code, timeout=settings.render_timeout).result
        image = Path(info["image_path"])
        if not image.is_file() or image.stat().st_size == 0:
            raise ValueError(f"blender reported {image} but it is missing or empty")
        return info


def create_server(settings: Settings | None = None, client: BlenderClient | None = None) -> FastMCP:
    settings = settings or Settings()
    client = client or BlenderClient.from_settings(settings)
    profiles_dir = settings.profiles_dir or settings.root / "assets" / "profiles"
    server = FastMCP("blender-lab", instructions=INSTRUCTIONS)
    _register_basic_tools(server, client, settings)
    _register_object_tools(server, client)
    _register_camera_tools(server, client, profiles_dir)
    _register_profile_tools(server, profiles_dir)
    _register_render_tools(server, client, settings)
    return server
