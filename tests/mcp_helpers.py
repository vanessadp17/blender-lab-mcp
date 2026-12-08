import asyncio
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session

from blender_lab.bridge.client import BlenderClient
from blender_lab.config import Settings
from blender_lab.mcp_server import create_server


def call(server: FastMCP, tool: str, **arguments: Any) -> tuple[bool, dict[str, Any]]:
    async def run() -> tuple[bool, dict[str, Any]]:
        async with create_connected_server_and_client_session(server._mcp_server) as session:
            outcome = await session.call_tool(tool, arguments)
            return outcome.isError, outcome.structuredContent or {}

    return asyncio.run(run())


def server_for(port: int, tmp_path: Path) -> FastMCP:
    settings = Settings(root=tmp_path)
    return create_server(settings, BlenderClient("127.0.0.1", port, 1.0))
