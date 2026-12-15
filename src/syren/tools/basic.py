from typing import Any

from mcp.server.fastmcp import FastMCP

from syren import __version__
from syren.bridge.client import BlenderClient, BlenderUnavailable
from syren.bridge.snippets import build_call, with_mark
from syren.config import Settings

INSTRUCTIONS = """\
Start with blender_status to confirm Blender is reachable.
Blender scene units are metres by default: convert millimetres to metres (divide by 1000)
when writing bpy code yourself, and read sizes back to verify nothing is 10x off.
execute_blender_code runs arbitrary Python inside Blender. Assign a dict to `result` to
return data, and say with changes_scene whether the code changes the file or only reads it.
Prefer a dedicated tool when one exists."""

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
            code = build_call("syren.blender_side.probe", "probe")
            return {"connected": True, **client.execute(code).result}
        except BlenderUnavailable as exc:
            return {"connected": False, "error": str(exc), "hint": HINT}

    @server.tool()
    def execute_blender_code(code: str, changes_scene: bool) -> dict[str, Any]:
        """Run Python inside Blender. Assign a dict to `result` to return data.

        changes_scene says whether the code changes the open file in any way. True marks the file
        as changed by syren; pass False for code that only reads, so a user's own file stays
        unmarked.
        """
        outcome = client.execute(with_mark(code) if changes_scene else code, strict_json=False)
        return {"result": outcome.result, "stdout": outcome.stdout, "stderr": outcome.stderr}
