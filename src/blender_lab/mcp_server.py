import math
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from blender_lab import __version__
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
"""

HINT = (
    "Start Blender with the Blender Lab MCP add-on enabled and online access on "
    "(default port 9876), or run: blender --background --online-mode --command blender_mcp"
)

Mm = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Pct = Annotated[float, Field(gt=-100, lt=100, allow_inf_nan=False)]
Px = Annotated[int, Field(gt=0)]
ENGINES = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE", "workbench": "BLENDER_WORKBENCH"}


def create_server(settings: Settings | None = None, client: BlenderClient | None = None) -> FastMCP:
    settings = settings or Settings()
    client = client or BlenderClient.from_settings(settings)
    server = FastMCP("blender-lab", instructions=INSTRUCTIONS)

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
            expected = list(size_mm)
        else:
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
            expected = [diameter_mm, diameter_mm, height_mm]
        info = client.execute(code).result
        actual = info["dimensions_mm"]
        if not all(
            math.isclose(a, r, rel_tol=1e-4, abs_tol=1e-3)
            for a, r in zip(actual, expected, strict=True)
        ):
            raise ValueError(f"blender reports {actual} mm but {expected} mm was requested")
        return info

    @server.tool()
    def create_camera(
        name: str,
        focal_length_mm: Mm,
        sensor_width_mm: Mm,
        resolution_px: tuple[Px, Px],
        location_mm: tuple[float, float, float] = (0, 0, 0),
        target_name: str | None = None,
        look_at_mm: tuple[float, float, float] | None = None,
        frame_offset_pct: tuple[Pct, Pct] = (0, 0),
    ) -> dict[str, Any]:
        """Create a camera at location_mm with real optics and aim it at a target, level.

        Aim at the bounding box centre of target_name or at the world point look_at_mm, exactly
        one of them. resolution_px is (width, height). The target lands frame_offset_pct (x, y)
        from the image centre, as a percent of the half frame: x positive is right, y positive is
        up. The result reports where the target landed and, for an object, whether all of it is in
        the frame. The camera becomes the scene camera.
        """
        if (target_name is None) == (look_at_mm is None):
            raise ValueError("aim at exactly one of target_name and look_at_mm")
        aim = {"target_name": target_name} if look_at_mm is None else {"look_at_mm": look_at_mm}
        code = build_call(
            "blender_lab.blender_side.camera",
            "create_camera",
            name=name,
            location_mm=tuple(location_mm),
            focal_length_mm=focal_length_mm,
            sensor_width_mm=sensor_width_mm,
            resolution_px=tuple(resolution_px),
            frame_offset_pct=tuple(frame_offset_pct),
            **aim,
        )
        info = client.execute(code).result
        optics = [info["focal_length_mm"], info["sensor_width_mm"], *info["resolution_px"]]
        wanted = [focal_length_mm, sensor_width_mm, *resolution_px]
        if not all(
            math.isclose(a, r, rel_tol=1e-4, abs_tol=1e-3)
            for a, r in zip(optics, wanted, strict=True)
        ):
            raise ValueError(f"blender reports optics {optics} but {wanted} was requested")
        landed = info["frame_offset_pct"]
        if not all(
            math.isclose(a, r, abs_tol=0.01) for a, r in zip(landed, frame_offset_pct, strict=True)
        ):
            raise ValueError(f"the target landed at {landed} % but {list(frame_offset_pct)} %")
        return info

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

    return server
