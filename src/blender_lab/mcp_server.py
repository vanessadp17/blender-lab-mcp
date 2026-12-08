from typing import Any

from mcp.server.fastmcp import FastMCP

from blender_lab import __version__
from blender_lab.bridge.client import BlenderClient, BlenderUnavailable
from blender_lab.bridge.snippets import build_call
from blender_lab.config import Settings

INSTRUCTIONS = """\
Blender Lab builds true-scale scenes in a running Blender and renders them.

Start with blender_status to confirm Blender is reachable.
Blender scene units are metres by default: convert millimetres to metres (divide by 1000)
when writing bpy code yourself, and read sizes back to verify nothing is 10x off.
execute_blender_code runs arbitrary Python inside Blender. Assign a dict to `result` to
return data. Prefer a dedicated tool when one exists.
"""

HINT = (
    "Start Blender with the Blender Lab MCP add-on enabled and online access on "
    "(default port 9876), or run: blender --background --online-mode --command blender_mcp"
)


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

    return server
