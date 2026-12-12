from typing import Any

from mcp.server.fastmcp import FastMCP

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call

INSTRUCTIONS = """\
list_objects names every object in the scene with its type, parent and label."""

MODULE = "blender_lab.blender_side.inspect"


def register(server: FastMCP, client: BlenderClient) -> None:
    @server.tool()
    def list_objects() -> dict[str, Any]:
        """List every object in the scene with its type, parent name and label, sorted by name."""
        return client.execute(build_call(MODULE, "list_objects")).result
