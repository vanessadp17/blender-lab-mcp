from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call
from blender_lab.config import Settings
from blender_lab.formats import FORMATS, ImageFormat, format_settings
from blender_lab.tools import Px

INSTRUCTIONS = """\
render_camera renders through a camera and saves the image under out/<project>/ as a numbered
file with a json of the camera pose, optics and aim beside it. Pick the image format, the engine
and the device; cycles on the cpu is the default."""

ENGINES = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE", "workbench": "BLENDER_WORKBENCH"}


def register(server: FastMCP, client: BlenderClient, settings: Settings) -> None:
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
