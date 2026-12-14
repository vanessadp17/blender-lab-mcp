import asyncio
import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import CallToolResult, TextContent

from syren.bridge.client import BlenderClient
from syren.config import Settings
from syren.mcp_server import create_server


def call(server: FastMCP, tool: str, **arguments: Any) -> tuple[bool, dict[str, Any]]:
    outcome = _call(server, tool, arguments)
    return outcome.isError, outcome.structuredContent or {}


def call_text(server: FastMCP, tool: str, **arguments: Any) -> tuple[bool, str]:
    outcome = _call(server, tool, arguments)
    return outcome.isError, "".join(c.text for c in outcome.content if isinstance(c, TextContent))


def _call(server: FastMCP, tool: str, arguments: dict[str, Any]) -> CallToolResult:
    async def run() -> CallToolResult:
        async with create_connected_server_and_client_session(server._mcp_server) as session:
            return await session.call_tool(tool, arguments)

    return asyncio.run(run())


def server_for(port: int, tmp_path: Path) -> FastMCP:
    settings = Settings(assets_dir=tmp_path / "assets")
    return create_server(settings, BlenderClient("127.0.0.1", port, 1.0))


PHONE_LENS: dict[str, object] = {
    "focal_length_mm": 5.1,
    "sensor_width_mm": 6.79,
    "resolution_px": [4032, 3024],
    "f_number": 1.6,
    "source": "https://example.test/exif",
}


HIGH: dict[str, object] = {"resolution_px": [8064, 6048], "source": "https://example.test/48mp"}
WITH_MODES: dict[str, object] = {
    "main": {
        **PHONE_LENS,
        "modes": {
            "48mp": HIGH,
            "2x": {"sensor_width_mm": 3.395, "source": "https://example.test/2x"},
        },
    }
}

ZOOM_LENS: dict[str, object] = {
    "range": [{"focal_length_mm": 24, "f_number": 2.8}, {"focal_length_mm": 70, "f_number": 4}],
    "sensor_width_mm": 36,
    "resolution_px": [6000, 4000],
    "source": "https://example.test/zoom",
}


ZOOMING: dict[str, object] = {
    "tele": {
        **PHONE_LENS,
        "focal_length_mm": 15,
        "sensor_width_mm": 4.8,
        "f_number": 2.8,
        "zoom_from": 5,
    },
    "main": {
        **PHONE_LENS,
        "zoom_from": 1,
        "modes": {
            "2x": {"sensor_width_mm": 3.395, "source": "https://example.test/2x", "zoom_from": 2}
        },
    },
}


def write_phone(tmp_path: Path, lenses: dict[str, object] | None = None, **more: object) -> None:
    folder = tmp_path / "builtin_profiles"
    folder.mkdir(parents=True, exist_ok=True)
    data = {"name": "Phone One", "maker": "Acme", "lenses": lenses or {"main": PHONE_LENS}, **more}
    (folder / "phone_one.json").write_text(json.dumps(data))
