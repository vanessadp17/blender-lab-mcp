import typer

from blender_lab import __version__
from blender_lab.bridge.client import BlenderClient, BlenderUnavailable
from blender_lab.bridge.snippets import build_call
from blender_lab.config import Settings
from blender_lab.mcp_server import create_server
from blender_lab.tools.basic import HINT

app = typer.Typer(no_args_is_help=True, add_completion=False)


@app.command()
def version() -> None:
    typer.echo(__version__)


@app.command()
def serve() -> None:
    settings = Settings()
    client = BlenderClient.from_settings(settings)
    try:
        client.execute(build_call("blender_lab.blender_side.probe", "probe"))
    except BlenderUnavailable as exc:
        typer.echo(f"blender is not reachable: {exc}\n{HINT}", err=True)
    create_server(settings, client).run()
