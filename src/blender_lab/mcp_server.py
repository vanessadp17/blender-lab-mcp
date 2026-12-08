from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call
from blender_lab.config import Settings
from blender_lab.formats import FORMATS, ImageFormat, format_settings
from blender_lab.tools import Px, basic, camera, objects, profiles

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

ENGINES = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE", "workbench": "BLENDER_WORKBENCH"}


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
    basic.register(server, client, settings)
    objects.register(server, client)
    camera.register(server, client, profiles_dir)
    profiles.register(server, profiles_dir)
    _register_render_tools(server, client, settings)
    return server
