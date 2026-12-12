from mcp.server.fastmcp import FastMCP

from blender_lab.bridge.client import BlenderClient
from blender_lab.config import Settings
from blender_lab.tools import basic, camera, inspect, look, objects, profiles, project, render

INTRO = """\
Blender Lab builds true-scale scenes in a running Blender and renders them."""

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
            profiles.INSTRUCTIONS,
        )
    )
    + "\n"
)


def create_server(settings: Settings | None = None, client: BlenderClient | None = None) -> FastMCP:
    settings = settings or Settings()
    client = client or BlenderClient.from_settings(settings)
    profiles_dir = settings.profiles_dir or settings.root / "assets" / "profiles"
    server = FastMCP("blender-lab", instructions=INSTRUCTIONS)
    basic.register(server, client, settings)
    project.register(server, client, settings, profiles_dir)
    objects.register(server, client)
    look.register(server, client)
    inspect.register(server, client)
    camera.register(server, client, profiles_dir)
    profiles.register(server, profiles_dir)
    render.register(server, client, settings)
    return server
