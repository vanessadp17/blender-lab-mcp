from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_call

INSTRUCTIONS = """\
list_objects names every object in the scene with its type, parent and label. get_object reads
one object's size, world position and rotation back in millimetres and degrees, to verify a build
at any time. list_cameras shows every camera with its optics, pose, profile and aim, and which one
is the scene camera."""

MODULE = "syren.blender_side.inspect"


def register(server: FastMCP, client: BlenderClient) -> None:
    @server.tool()
    def list_objects() -> dict[str, Any]:
        """List every object in the scene with its type, parent name and label, sorted by name."""
        return client.execute(build_call(MODULE, "list_objects")).result

    @server.tool()
    def get_object(name: Annotated[str, Field(min_length=1)]) -> dict[str, Any]:
        """Read one object's size, world location and rotation, parent name and label.

        dimensions_mm and location_mm are millimetres, rotation_deg is XYZ Euler in degrees.
        """
        return client.execute(build_call(MODULE, "get_object", name=name)).result

    @server.tool()
    def list_cameras() -> dict[str, Any]:
        """List every camera with its optics, world pose, profile, aperture and aim target.

        Lengths are millimetres and angles degrees. Profile, lens, f_number, focus and target are
        null for a camera not made by create_camera. frame is the full sensor and resolution
        before the crop. is_scene_camera marks the one that renders.
        """
        return client.execute(build_call(MODULE, "list_cameras")).result
