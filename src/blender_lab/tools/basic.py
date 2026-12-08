from typing import Any

from mcp.server.fastmcp import FastMCP

from blender_lab import __version__
from blender_lab.bridge.client import BlenderClient, BlenderUnavailable
from blender_lab.bridge.snippets import build_call
from blender_lab.config import Settings

HINT = (
    "Start Blender with the Blender Lab MCP add-on enabled and online access on "
    "(default port 9876), or run: blender --background --online-mode --command blender_mcp"
)


def register(server: FastMCP, client: BlenderClient, settings: Settings) -> None:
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
