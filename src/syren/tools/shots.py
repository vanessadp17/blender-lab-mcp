from collections.abc import Sequence
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_call
from syren.config import Settings
from syren.formats import ImageFormat
from syren.optics import Crop
from syren.rendering import OpenDataset, RenderOptions, Switches, open_dataset
from syren.shots import CAMERA, Circle, Finite, Name, Point, Shot, orbit, render_shot_list
from syren.tools import Mm, Pct, Px

INSTRUCTIONS = """\
render_shots renders many views of one scene in one call. Each shot names an existing camera and
changes only what it gives, such as its place, its aim, its lens or its focus, and the cameras are
put back afterwards. It takes the same render settings as render_camera, once for all shots.
orbit_shots makes such a list around a target, at one distance and height, without rendering."""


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
        sensor_width_mm and resolution_px, change its optics. crop cuts the frame as in
        create_camera, always from the full frame, and "none" brings that back. A camera keeps its
        crop when its optics change. f_number and focus_mm set the depth
        of field, focused on the target unless focus_mm is given. parent_name mounts it on that
        object, or takes it off its parent when empty, and the camera keeps its place in the
        world. split puts that image in a split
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

    @server.tool()
    def orbit_shots(
        camera_name: Name,
        distance_mm: Mm,
        height_mm: Finite,
        count: int,
        target_name: Name | None = None,
        look_at_mm: Point | None = None,
        start_deg: Finite = 0,
        span_deg: Finite = 360,
        frame_offset_pct: tuple[Pct, Pct] | None = None,
        profile: Name | None = None,
        lens: Name | None = None,
        focal_length_mm: Mm | None = None,
        sensor_width_mm: Mm | None = None,
        resolution_px: tuple[Px, Px] | None = None,
        crop: Crop | None = None,
        f_number: Mm | None = None,
        focus_mm: Mm | None = None,
        split: Name | None = None,
    ) -> dict[str, Any]:
        """Make a shot list that circles a target, for render_shots. Nothing is rendered.

        The camera stands distance_mm from the centre of target_name or look_at_mm, measured
        level, at height_mm above the floor, and each shot aims at the target. count shots
        (at most 1000) are spread evenly over span_deg from start_deg. At 0 degrees the camera
        is on the -Y side looking along +Y, and angles grow counterclockwise seen from above. A
        full circle of 360 does not repeat its first view; a smaller span is an arc with both
        ends included.

        frame_offset_pct, profile and lens or the optics, crop, f_number, focus_mm and split are
        copied into every shot. Check or change the list as you like, join it with others, such
        as an orbit at another height or with another lens, then pass it to render_shots.
        """
        if (target_name is None) == (look_at_mm is None):
            raise ValueError("go around exactly one of target_name and look_at_mm")
        centre: Sequence[float]
        if look_at_mm is not None:
            centre, aim = look_at_mm, {"look_at_mm": look_at_mm}
        else:
            code = build_call(CAMERA, "target_centre", target_name=target_name)
            centre, aim = client.execute(code).result["centre_mm"], {"target_name": target_name}
        shared = {
            "frame_offset_pct": frame_offset_pct,
            "profile": profile,
            "lens": lens,
            "focal_length_mm": focal_length_mm,
            "sensor_width_mm": sensor_width_mm,
            "resolution_px": resolution_px,
            "crop": crop,
            "f_number": f_number,
            "focus_mm": focus_mm,
            "split": split,
        }
        circle = Circle(centre, distance_mm, height_mm, count, start_deg, span_deg)
        given = {key: value for key, value in shared.items() if value is not None}
        made = orbit(camera_name, circle, aim, given)
        return {"shots": [shot.model_dump(mode="json", exclude_none=True) for shot in made]}
