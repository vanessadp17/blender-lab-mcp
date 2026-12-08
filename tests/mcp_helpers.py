import asyncio
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session


def call(server: FastMCP, tool: str, **arguments: Any) -> tuple[bool, dict[str, Any]]:
    async def run() -> tuple[bool, dict[str, Any]]:
        async with create_connected_server_and_client_session(server._mcp_server) as session:
            outcome = await session.call_tool(tool, arguments)
            return outcome.isError, outcome.structuredContent or {}

    return asyncio.run(run())
