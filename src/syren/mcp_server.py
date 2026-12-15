import json
from collections.abc import Sequence
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ContentBlock

from syren.bridge.client import BlenderClient
from syren.config import Settings
from syren.optics import NAMES, OPTICS
from syren.shots import AIMS
from syren.tools import (
    basic,
    camera,
    inspect,
    layouts,
    look,
    objects,
    profiles,
    project,
    render,
    shots,
)

INTRO = """\
Syren builds true-scale scenes in a running Blender and renders them."""

INSTRUCTIONS = (
    "\n\n".join(
        (
            INTRO,
            basic.INSTRUCTIONS,
            project.INSTRUCTIONS,
            objects.INSTRUCTIONS,
            look.INSTRUCTIONS,
            inspect.INSTRUCTIONS,
            camera.INSTRUCTIONS,
            render.INSTRUCTIONS,
            shots.INSTRUCTIONS,
            layouts.INSTRUCTIONS,
            profiles.INSTRUCTIONS,
        )
    )
    + "\n"
)


INSIDE = {"optics": OPTICS | NAMES, "aim": AIMS}


class StrictServer(FastMCP):
    async def call_tool(
        self, name: str, arguments: dict[str, Any]
    ) -> Sequence[ContentBlock] | dict[str, Any]:
        for tool in await self.list_tools():
            known = tool.inputSchema["properties"]
            # fastmcp drops an argument it does not know, so the call would do less than asked
            if tool.name == name and (unknown := sorted(arguments.keys() - known.keys())):
                takes = ", ".join(known) or "no arguments"
                message = f"{name} does not take {', '.join(unknown)}; it takes {takes}"
                raise ValueError(message + _moved(known, {key: arguments[key] for key in unknown}))
        return await super().call_tool(name, arguments)


def _moved(known: dict[str, Any], unknown: dict[str, Any]) -> str:
    hints: list[str] = []
    for argument, keys in INSIDE.items():
        inside = {key: value for key, value in unknown.items() if key in keys}
        if inside and argument in known:
            hints.append(f"{argument}={json.dumps(inside)}")
    return f"; give {' and '.join(hints)} instead" if hints else ""


def create_server(settings: Settings | None = None, client: BlenderClient | None = None) -> FastMCP:
    settings = settings or Settings()
    client = client or BlenderClient.from_settings(settings)
    server = StrictServer("syren", instructions=INSTRUCTIONS)
    basic.register(server, client, settings)
    project.register(server, client, settings, settings.profiles_dir)
    objects.register(server, client, settings)
    look.register(server, client, settings)
    inspect.register(server, client)
    camera.register(server, client, settings.profiles_dir)
    profiles.register(server, settings.profiles_dir)
    render.register(server, client, settings)
    shots.register(server, client, settings)
    layouts.register(server)
    return server
