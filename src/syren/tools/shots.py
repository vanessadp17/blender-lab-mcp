from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from syren.bridge.client import BlenderClient
from syren.config import Settings
from syren.formats import ImageFormat
from syren.rendering import OpenDataset, RenderOptions, Switches, open_dataset
from syren.shots import Shot, render_shot_list
from syren.tools import Px

INSTRUCTIONS = """\
render_shots renders many views of one scene in one call. Each shot names an existing camera and
changes only what it gives, such as its place, its aim, its lens or its focus, and the cameras are
put back afterwards. It takes the same render settings as render_camera, once for all shots."""


def register(server: FastMCP, client: BlenderClient, settings: Settings) -> None:
    @server.tool()
    def render_shots(
        shots: Annotated[list[Shot], Field(min_length=1)],
        format: ImageFormat | None = None,
        engine: Literal["cycles", "eevee", "workbench"] = "cycles",
        samples: Px = 64,
        device: Literal["cpu", "gpu"] = "cpu",
        quality: int | None = None,
        dataset: str | None = None,
        masks: bool = True,
        depth: bool = False,
        normals: bool = False,
        boxes: bool = False,
        layout: str | None = None,
        split: str | None = None,
    ) -> dict[str, Any]:
        """Render a list of shots, each through an existing camera that it may move first.

        A shot gives camera_name and only what changes; anything left out keeps the camera's
        value. location_mm moves it. target_name or look_at_mm with frame_offset_pct aim it as in
        create_camera, and a camera that keeps its target is aimed at it again after a move.
        rotation_deg instead sets its XYZ Euler angles in degrees, where x is 90 for a level view
        and z is the heading, and drops its target. profile and lens, or focal_length_mm,
        sensor_width_mm and resolution_px, change its optics. f_number and focus_mm set the depth
        of field, focused on the target unless focus_mm is given. split puts that image in a split
        of the dataset, overriding split. Shots that give no split share split, or without it
        one split chosen once for the whole list, because views that look alike must not be
        both trained and checked on. A dataset made from one list therefore has an empty val,
        which YOLO needs images in: render another arrangement or scene into it with
        split="val".

        Everything is checked before the first render, and a list with any fault renders nothing.
        The cameras are put back as they were after the last shot, also when one fails. A failed
        shot stops the list; the shots before it keep their files. Another project opened between
        two shots stops it too, and then the cameras are left as they are.

        The other arguments are those of render_camera and apply to every shot. The result holds,
        for each shot, the camera as it was posed and what render_camera would return for it.
        """
        switches = Switches(format, quality, masks, depth, normals, boxes)
        options = RenderOptions(
            format=format or ImageFormat.PNG,
            quality=quality,
            engine=engine,
            samples=samples,
            device=device,
            needs=switches.needs,
        )
        opened: OpenDataset | None = None
        if dataset is not None:
            opened = open_dataset(client, settings, dataset, layout, split)
            switches.refuse_with(opened)
        elif layout is not None:
            raise ValueError("a layout needs a dataset")
        rendered = render_shot_list(client, settings, shots, options, opened, split)
        return {"shots": rendered}
