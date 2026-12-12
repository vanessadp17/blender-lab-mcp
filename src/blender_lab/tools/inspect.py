from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call

INSTRUCTIONS = """\
list_objects names every object in the scene with its type, parent and label. get_object reads
one object's size, world position and rotation back in millimetres and degrees, to verify a build
at any time."""

MODULE = "blender_lab.blender_side.inspect"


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
