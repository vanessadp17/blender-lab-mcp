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
and the device; cycles on the cpu is the default. When objects have labels it also saves two masks,
NNNN_mask.png with the label of each pixel and NNNN_objects.png with the object, and the json maps
their ids to names. Label the objects before rendering images meant for a dataset."""

ENGINES = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE", "workbench": "BLENDER_WORKBENCH"}


def _check_written(image: Path) -> None:
    if not image.is_file() or image.stat().st_size == 0:
        raise ValueError(f"blender reported {image} but it is missing or empty")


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

        When the scene has labelled objects, two masks of the same size are saved beside the image:
        mask_path is 8-bit grey with the label id of each pixel, object_mask_path is 16-bit grey
        with the object id, and 0 is background in both. The json holds labels as {label: id} and
        objects with their id, name, label and parent_id. Both paths are null without labels.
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
        for key in ("image_path", "mask_path", "object_mask_path"):
            if info.get(key) is not None:
                _check_written(Path(info[key]))
        return info
