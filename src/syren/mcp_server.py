from mcp.server.fastmcp import FastMCP

from syren.bridge.client import BlenderClient
from syren.config import Settings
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


def create_server(settings: Settings | None = None, client: BlenderClient | None = None) -> FastMCP:
    settings = settings or Settings()
    client = client or BlenderClient.from_settings(settings)
    server = FastMCP("syren", instructions=INSTRUCTIONS)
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
