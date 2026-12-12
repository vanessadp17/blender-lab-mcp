import os
from typing import Any

import typer

from blender_lab import __version__, config
from blender_lab.bridge.client import BlenderClient, BlenderUnavailable
from blender_lab.bridge.snippets import build_call
from blender_lab.config import ENV_PREFIX, Settings
from blender_lab.mcp_server import create_server
from blender_lab.tools.basic import HINT

app = typer.Typer(no_args_is_help=True, add_completion=False)
config_app = typer.Typer(no_args_is_help=True, help="Read and change the settings kept for you.")
app.add_typer(config_app, name="config")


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


@config_app.command("set")
def config_set(key: str, value: str) -> None:
    """Remember a setting, for example: blab config set out_dir D:/Renders"""
    if key not in Settings.model_fields:
        known = ", ".join(Settings.model_fields)
        raise typer.BadParameter(f"unknown key {key!r}, use one of: {known}")
    try:
        stored: dict[str, Any] = {**config.read_config(), key: value}
        stored[key] = Settings(**stored).model_dump(mode="json")[key]
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(f"saved {key} in {config.write_config(stored)}; restart blab serve to use it")
    variable = f"{ENV_PREFIX}{key.upper()}"
    if variable in os.environ:
        typer.echo(f"{variable} is set and overrides this value", err=True)


@config_app.command("unset")
def config_unset(key: str) -> None:
    """Forget a setting and go back to its default."""
    stored = config.read_config()
    if key not in stored:
        raise typer.BadParameter(f"{key!r} is not stored in {config.config_path()}")
    del stored[key]
    config.write_config(stored)


@config_app.command("show")
def config_show() -> None:
    """Print the config file path and the value each setting has now."""
    typer.echo(f"# {config.config_path()}")
    for key, value in Settings().model_dump(mode="json").items():
        typer.echo(f"{key} = {value}")
