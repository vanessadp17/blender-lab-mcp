import math
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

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

create_object builds a box or a cylinder at true size from millimetres, with its origin at the
centre of its base, and returns the size read back from Blender.
"""

HINT = (
    "Start Blender with the Blender Lab MCP add-on enabled and online access on "
    "(default port 9876), or run: blender --background --online-mode --command blender_mcp"
)

Mm = Annotated[float, Field(gt=0, allow_inf_nan=False)]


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

    @server.tool()
    def create_object(
        name: str,
        size_mm: tuple[Mm, Mm, Mm] | None = None,
        location_mm: tuple[float, float, float] = (0, 0, 0),
        shape: Literal["box", "cylinder"] = "box",
        diameter_mm: Mm | None = None,
        height_mm: Mm | None = None,
        parent_name: str | None = None,
        label: Annotated[str, Field(min_length=1)] | None = None,
    ) -> dict[str, Any]:
        """Create a box (size_mm x, y, z) or a cylinder (diameter_mm, height_mm) in millimetres.

        The base centre sits at location_mm, in world space. With parent_name the new object is
        parented to that existing object and does not move. label is stored as a custom property.
        """
        extra = {
            key: value
            for key, value in {"parent_name": parent_name, "label": label}.items()
            if value is not None
        }
        if shape == "box":
            if size_mm is None or diameter_mm is not None or height_mm is not None:
                raise ValueError("a box takes size_mm and nothing else")
            code = build_call(
                "blender_lab.blender_side.objects",
                "create_box",
                name=name,
                size_mm=tuple(size_mm),
                location_mm=tuple(location_mm),
                **extra,
            )
            expected = list(size_mm)
        else:
            if diameter_mm is None or height_mm is None or size_mm is not None:
                raise ValueError("a cylinder takes diameter_mm and height_mm and nothing else")
            code = build_call(
                "blender_lab.blender_side.objects",
                "create_cylinder",
                name=name,
                diameter_mm=diameter_mm,
                height_mm=height_mm,
                location_mm=tuple(location_mm),
                **extra,
            )
            expected = [diameter_mm, diameter_mm, height_mm]
        info = client.execute(code).result
        actual = info["dimensions_mm"]
        if not all(
            math.isclose(a, r, rel_tol=1e-4, abs_tol=1e-3)
            for a, r in zip(actual, expected, strict=True)
        ):
            raise ValueError(f"blender reports {actual} mm but {expected} mm was requested")
        return info

    return server
