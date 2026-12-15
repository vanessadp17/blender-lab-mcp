from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_change
from syren.optics import Camera, Crop, Frame, NewOptics, Optics, reframe, with_profile
from syren.shots import Aim, Name, NewAim, Point, Shot, apply_pose, edit_pose
from syren.tools import Mm, check_close

INSTRUCTIONS = """\
create_camera adds a camera with real optics (focal length and sensor width in millimetres) and
aims it at an object or a point, such as optics={"profile": "iphone_15_pro", "lens": "tele"} and
aim={"target_name": "table", "frame_offset_pct": [70, 50]}. frame_offset_pct places the target in
the image as a percent of the half frame from its centre: (0, 0) is centred, (70, 50) is right of
centre and above it, and 100 is an edge. It returns whether the whole object is inside the frame.
edit_camera changes an existing camera and keeps the change: where it stands, what it looks at, its
lens or its focus. It gives only what changes and reports the new framing.
Both take portrait=true for a phone held upright, and crop to cut the image to a shape such as
{"aspect_ratio": [16, 9]} or to a size in pixels. The turn comes first, then the crop and then the
aim, so frame_offset_pct is a percent of the final image."""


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
        optics: NewOptics,
        aim: NewAim,
        location_mm: tuple[float, float, float] = (0, 0, 0),
        portrait: bool = False,
        crop: Crop | None = None,
        f_number: Mm | None = None,
        focus_mm: Mm | None = None,
        parent_name: Name | None = None,
    ) -> dict[str, Any]:
        """Create a camera at location_mm with real optics and aim it at a target, level.

        aim is {"target_name": "table"} for the bounding box centre of an object, or
        {"look_at_mm": [0, 0, 500]} for a world point. Either takes "frame_offset_pct": [x, y],
        which places the target that far from the image centre as a percent of the half frame: x
        positive is right, y positive is up. The result reports where the target landed and, for an
        object, whether all of it is in the frame. The camera becomes the scene camera.

        optics is a lens of a device profile (see list_profiles), such as
        {"profile": "iphone_15_pro", "lens": "tele"}, where lens is main when left out. A lens that
        lists modes takes one too, such as "mode": "48mp", and without it makes the default photo.
        For a phone that lists a zoom, {"profile": "my_phone", "zoom": 7} picks the lens and mode
        as the phone does and zooms the rest digitally; the result names what it picked.
        Or give own values such as {"focal_length_mm": 50}. Own values are a full frame camera
        unless they give another sensor_width_mm or resolution_px (width, height). A profile takes
        them too: "resolution_px": [1008, 756] makes a small preview in the shape of the full image,
        and another focal length or sensor width is no longer that lens, so the camera loses its
        name. A mode has its own sensor width, so the two do not go together. A mode that uses part
        of the sensor, such as a 2x, is rendered with the pixels the sensor has there and enlarged
        to the size of the photo, as the phone does.

        A lens that lists a range is a zoom lens: focal_length_mm picks any place in it, and the
        wide end is used when it is left out. Give f_number too between two points of the range
        with different f-numbers.

        portrait holds the camera upright: 4032 x 3024 becomes 3024 x 4032 and sees more above and
        below. Give resolution_px as for the wide image. A frame that is already taller than wide
        stays as it is. crop then cuts the frame before the camera is aimed, so frame_offset_pct is
        a percent of the cropped image. It is centred, and it cuts and never stretches:
        {"aspect_ratio": [16, 9]} for a shape, or one number such as 2.39, {"size_px": [2000, 1500]}
        for an exact size, "none" for the full frame. f_number sets the depth of field, focused on
        the target or at focus_mm. parent_name mounts the camera on that object, such as a rig;
        location_mm stays a world position, so the camera does not move, and it follows the parent
        afterwards.
        """
        extras = {"portrait": portrait, "crop": crop, "f_number": f_number, "focus_mm": focus_mm}
        given = with_profile(profiles_dir, optics, f_number)
        given |= {key: value for key, value in extras.items() if value is not None}
        frame = Frame(
            sensor_width_mm=given["sensor_width_mm"], resolution_px=given["resolution_px"]
        )
        fields, _ = reframe(given, Camera(focal_length_mm=given["focal_length_mm"], frame=frame))
        if parent_name is not None:
            fields["parent_name"] = parent_name
        target = {"frame_offset_pct": (0, 0)} | aim.model_dump(exclude_none=True)
        code = build_change(
            "syren.blender_side.camera",
            "create_camera",
            name=name,
            location_mm=tuple(location_mm),
            **target,
            **fields,
        )
        info = client.execute(code).result
        wanted = [fields["focal_length_mm"], fields["sensor_width_mm"], *fields["resolution_px"]]
        _verify_camera(info, wanted, target["frame_offset_pct"])
        return info

    @server.tool()
    def edit_camera(
        name: Name,
        location_mm: Point | None = None,
        aim: Aim | None = None,
        optics: Optics | None = None,
        portrait: bool | None = None,
        crop: Crop | None = None,
        f_number: Mm | None = None,
        focus_mm: Mm | None = None,
        parent_name: str | None = None,
    ) -> dict[str, Any]:
        """Change an existing camera and keep the change. Anything left out stays as it is.

        location_mm moves it. aim gives it a target as in create_camera, and a camera that keeps
        its target is aimed at it again after a move. {"frame_offset_pct": [20, 10]} alone moves
        the target it has in the image, and {"rotation_deg": [90, 0, 45]} instead sets its XYZ
        Euler angles in degrees, where x is 90 for a level view and z is the heading, and drops its
        target. optics with a profile replaces all its optics, and own values change only what they
        name, such as {"focal_length_mm": 50}, which zooms a lens that has a range and keeps its
        f-number where the lens can. portrait turns it upright as in create_camera, and false turns
        it back. crop cuts the frame as in create_camera, always from the full frame,
        and "none" brings that back. A camera stays upright and keeps its crop when its optics
        change. f_number and focus_mm set the depth of field, focused on the target unless focus_mm
        is given. parent_name mounts it on that object, or takes it off its parent when empty; the
        camera keeps its place in the world, and location_mm and rotation_deg are world values. The
        result reports where the target landed and whether all of it is in the frame.
        """
        shot = Shot(
            camera_name=name,
            location_mm=location_mm,
            aim=aim,
            optics=optics,
            portrait=portrait,
            crop=crop,
            f_number=f_number,
            focus_mm=focus_mm,
            parent_name=parent_name,
        )
        if shot == Shot(camera_name=name):
            raise ValueError("give something to change")
        return apply_pose(client, edit_pose(client, profiles_dir, shot), {})
