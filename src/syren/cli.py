import json
import os
import shutil
import subprocess
import sys
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any

import typer

from syren import __version__, config, setup
from syren.bridge.client import BlenderClient, BlenderUnavailable, BridgeError
from syren.bridge.snippets import build_call
from syren.config import ENV_PREFIX, Settings
from syren.dataset import dataset, index, layout_library
from syren.dataset.layouts import read_layout
from syren.mcp_server import create_server
from syren.steps import Steps
from syren.tools.basic import HINT

FOLDERS = {"projects_dir": "Projects", "out_dir": "Renders"}

app = typer.Typer(no_args_is_help=True, add_completion=False)
mcp_app = typer.Typer(no_args_is_help=True, help="Connect AI clients to syren.")
app.add_typer(mcp_app, name="mcp")
config_app = typer.Typer(no_args_is_help=True, help="Read and change the settings kept for you.")
app.add_typer(config_app, name="config")
dataset_app = typer.Typer(no_args_is_help=True, help="Turn renders into a dataset.")
app.add_typer(dataset_app, name="dataset")


@app.command()
def version() -> None:
    typer.echo(__version__)


@mcp_app.command("serve")
def serve() -> None:
    """Start the server for one AI client, which normally runs this by itself."""
    settings = Settings()
    client = BlenderClient.from_settings(settings)
    try:
        client.execute(build_call("syren.blender_side.probe", "probe"))
    except BlenderUnavailable as exc:
        typer.echo(f"blender is not reachable: {exc}\n{HINT}", err=True)
    if _started_by_hand():
        typer.echo(
            "Waiting for an AI client. You do not need to run this yourself: "
            "syren setup tells your client to. Press Ctrl+C to stop.",
            err=True,
        )
    create_server(settings, client).run()


def _started_by_hand() -> bool:
    return sys.stdin.isatty()


@app.command("setup")
def setup_computer(
    yes: Annotated[
        bool, typer.Option("--yes", help="Install the Blender add-on without asking.")
    ] = False,
    projects_dir: Annotated[
        Path | None, typer.Option(file_okay=False, help="Keep projects in this folder.")
    ] = None,
    out_dir: Annotated[
        Path | None, typer.Option(file_okay=False, help="Keep renders in this folder.")
    ] = None,
    register: Annotated[
        bool | None,
        typer.Option("--register/--no-register", help="Add syren to Claude Code, or do not."),
    ] = None,
    bookmark: Annotated[
        bool | None,
        typer.Option(
            "--bookmark/--no-bookmark",
            help="Add the projects folder to Blender's file window, or do not.",
        ),
    ] = None,
) -> None:
    """Connect syren to Blender and to your AI client. Safe to run again."""
    steps = Steps.for_terminal()
    steps.start("Syren setup")
    serve = setup.serve_command()
    try:
        state, left = _set_up_blender(steps, yes=yes)
        _set_up_folders(steps, {"projects_dir": projects_dir, "out_dir": out_dir})
        _set_up_bookmark(steps, state.config_dir, wanted=bookmark)
    except (ValueError, OSError) as exc:
        steps.failed("Setup stopped", str(exc))
        raise typer.Exit(1) from exc
    if not _set_up_claude_code(steps, serve, register=register):
        steps.todo(
            "Connect your AI client",
            "Claude Code:",
            f"  claude {subprocess.list2cmdline(setup.register_arguments(serve))}",
            "Other clients:",
            f"  command {json.dumps(serve[0])}, arguments {json.dumps(serve[1:])}",
        )
        left.append("connect your AI client")
    steps.finish(_summary(left))


def _summary(left: list[str]) -> str:
    if not left:
        return "Ready. Start Blender, then ask your AI to build something"
    start = "One thing left" if len(left) == 1 else "Still to do"
    return f"Almost ready. {start}: {', '.join(left)}"


def _set_up_blender(steps: Steps, *, yes: bool) -> tuple[setup.AddOnState, list[str]]:
    with steps.working("Looking for Blender"):
        blender = setup.find_blender(Settings().blender_bin)
        version = setup.blender_version(blender)
    steps.done(f"Blender {version}", str(blender))
    with steps.working("Reading its add-ons"):
        state = setup.read_state(blender)
    add_on = f"Blender Lab add-on {setup.ADD_ON_VERSION}"
    if not state.ready:
        if not yes and not steps.interactive:
            raise ValueError("installing the Blender add-on needs your consent, add --yes")
        if yes or steps.consent(f"Install the {add_on}?", warning="Close Blender first"):
            with steps.working(f"Installing the {add_on}"):
                state = setup.install_add_on(blender)
    left: list[str] = []
    if state.ready:
        steps.done(add_on, "installed and enabled")
    else:
        steps.todo(f"{add_on} is not installed", "Run syren setup again to install it")
        left.append("install the add-on")
    if not state.online_access:
        _explain_online_access(steps)
        left.append("turn on online access")
    return state, left


def _explain_online_access(steps: Steps) -> None:
    steps.todo(
        "Online access is off",
        "In Blender: Edit > Preferences > System",
        "Turn on Allow Online Access",
    )


def _set_up_folders(steps: Steps, flags: dict[str, Path | None]) -> None:
    for key, folder in flags.items():
        if folder is not None:
            _store(key, str(folder))
    if steps.interactive and None in flags.values():
        while (key := _choose_folder(steps)) != "keep":
            current = str(getattr(Settings(), key))
            typed = steps.folder(FOLDERS[key] + " folder", current).strip()
            if typed not in ("", current):
                _store(key, typed)
    steps.done("Your files", *_folder_lines())


def _choose_folder(steps: Steps) -> str:
    choices = {key: f"Change {name.lower()} folder" for key, name in FOLDERS.items()}
    return steps.choose(
        "Where should syren keep your files?",
        _folder_lines(),
        {"keep": "Keep these folders", **choices},
    )


def _folder_lines() -> list[str]:
    settings = Settings()
    return [f"{name:<10}{_short(getattr(settings, key))}" for key, name in FOLDERS.items()]


def _short(path: Path) -> str:
    home = Path.home()
    return str(Path("~") / path.relative_to(home)) if path.is_relative_to(home) else str(path)


def _set_up_bookmark(steps: Steps, config_dir: Path, *, wanted: bool | None) -> None:
    folder = Settings().projects_dir
    if wanted is False:
        return
    if not setup.is_bookmarked(config_dir, folder):
        if wanted is None and not (
            steps.interactive
            and steps.consent(
                "Add a Syren bookmark to Blender's file window?",
                "It opens your projects folder",
                warning="Close Blender first, or it can remove the bookmark again",
            )
        ):
            return
        try:
            setup.add_bookmark(config_dir, folder)
        except OSError as exc:
            steps.todo("The bookmark was not added", str(exc))
            return
    steps.done("Syren bookmark", f"{_short(folder)} is in Blender's file window")


def _set_up_claude_code(steps: Steps, serve: list[str], *, register: bool | None) -> bool:
    claude = shutil.which("claude")
    if claude is None or register is False:
        return False
    if register is None and not (
        steps.interactive and steps.consent("Add syren to Claude Code?", "In every folder")
    ):
        return False
    try:
        with steps.working("Adding syren to Claude Code"):
            setup.register_claude_code(Path(claude), serve)
    except (ValueError, OSError) as exc:
        steps.todo("Claude Code did not accept syren", str(exc))
        return False
    steps.done("Claude Code", "syren is registered, restart Claude Code to use it")
    return True


@app.command()
def doctor() -> None:
    """Check everything syren needs to reach Blender, and say how to fix what is wrong."""
    steps = Steps.for_terminal()
    steps.start("Syren doctor")
    checks = [_check_package(steps), *_check_with_settings(steps)]
    if not all(checks):
        steps.finish("Fix what failed, then run syren doctor again")
        raise typer.Exit(1)
    steps.finish("Everything works")


def _check_package(steps: Steps) -> bool:
    try:
        archive = setup.packaged_add_on()
    except (ValueError, OSError) as exc:
        fix = "Run: uv tool install --reinstall syren"
        steps.failed("The add-on inside syren is damaged", str(exc), fix)
        return False
    steps.done(f"Syren {__version__}", f"{archive.name} matches its checksum")
    return True


def _check_with_settings(steps: Steps) -> list[bool]:
    try:
        settings = Settings()
    except ValueError as exc:
        fix = f"Correct {config.config_path()} or the {ENV_PREFIX} variable"
        steps.failed("The settings cannot be read", str(exc), fix)
        return [False]
    return [_check_blender(steps, settings), _check_connection(steps, settings)]


def _check_blender(steps: Steps, settings: Settings) -> bool:
    try:
        with steps.working("Looking for Blender"):
            blender = setup.find_blender(settings.blender_bin)
            version = setup.blender_version(blender)
    except ValueError as exc:
        steps.failed("No Blender to use", str(exc))
        return False
    steps.done(f"Blender {version}", str(blender))
    return _check_add_on(steps, blender)


def _check_add_on(steps: Steps, blender: Path) -> bool:
    try:
        with steps.working("Reading its add-ons"):
            state = setup.read_state(blender)
    except (ValueError, OSError) as exc:
        fix = "Check that Blender starts, then run: syren setup"
        steps.failed("The add-ons of Blender cannot be read", str(exc), fix)
        return False
    if not state.online_access:
        _explain_online_access(steps)
    if state.ready:
        steps.done(f"Blender Lab add-on {state.version}", "installed and enabled")
        return True
    if state.version is None:
        problem = "is not installed"
    elif state.version != setup.ADD_ON_VERSION:
        problem = f"is {state.version}, syren needs {setup.ADD_ON_VERSION}"
    else:
        problem = "is turned off"
    steps.failed(f"Blender Lab add-on {problem}", "Close Blender, then run: syren setup")
    return False


def _check_connection(steps: Steps, settings: Settings) -> bool:
    address = f"{settings.blender_host}:{settings.blender_port}"
    client = BlenderClient.from_settings(settings)
    try:
        with steps.working("Connecting to Blender"):
            probed = client.execute(build_call("syren.blender_side.probe", "probe"))
        version = str(probed.result["blender_version"])
    except BlenderUnavailable as exc:
        steps.failed("Blender is not reachable", str(exc), HINT)
        return False
    except (BridgeError, ValueError, KeyError) as exc:
        steps.failed(
            f"The answer from {address} is not the expected one",
            str(exc),
            "Restart Blender. If another program uses this port, give the add-on a free one, then",
            "run: syren config set blender_port <port>",
        )
        return False
    if setup.is_too_old(version):
        steps.failed(f"The open Blender is {version}", "Close it and start Blender 5.3 or later")
        return False
    steps.done(f"Connected to Blender {version}", address)
    return True


@config_app.command("set")
def config_set(key: str, value: str) -> None:
    """Remember a setting, for example: syren config set out_dir D:/Renders"""
    if key not in Settings.model_fields:
        known = ", ".join(Settings.model_fields)
        raise typer.BadParameter(f"unknown key {key!r}, use one of: {known}")
    try:
        path = _store(key, value)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(f"saved {key} in {path}; restart syren mcp serve to use it")


def _store(key: str, value: str) -> Path:
    stored: dict[str, Any] = {**config.read_config(), key: value}
    stored[key] = Settings(**stored).model_dump(mode="json")[key]
    path = config.write_config(stored)
    variable = f"{ENV_PREFIX}{key.upper()}"
    if variable in os.environ:
        typer.echo(f"{variable} is set and overrides this value", err=True)
    return path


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


@contextmanager
def _explained() -> Generator[None]:
    try:
        yield
    except (ValueError, OSError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc


def _report_skipped(skipped: list[str]) -> None:
    if skipped:
        typer.echo(f"skipped, the image is gone: {', '.join(skipped)}", err=True)


@dataset_app.command("index")
def dataset_index(project: str) -> None:
    """List the plain renders of a project in index.json, with the labels visible in each."""
    with _explained():
        path, skipped = index.build_index(Settings().out_dir / project)
    _report_skipped(skipped)
    typer.echo(path)


@dataset_app.command("export")
def dataset_export(
    project: str,
    name: Annotated[
        str | None, typer.Option(help="Name of the dataset, <project>_dataset if left out.")
    ] = None,
    layout: Annotated[
        str | None, typer.Option(help="Name of a layout, see syren dataset layouts.")
    ] = None,
    script: Annotated[Path | None, typer.Option(help="Layout script, instead of a layout.")] = None,
) -> None:
    """Save the plain renders of a project as a new dataset.

    Without a layout or a script the layout or layout_script setting is used, then the default.
    """
    settings = Settings()
    with _explained():
        if script is None:
            save, rules = layout_library.new_layout(settings, layout)
        elif layout is None:
            save, rules = dataset.load_layout_script(script), None
        else:
            raise ValueError("give a layout or a script, not both")
        target, count, skipped = dataset.export(
            settings.out_dir / project, name or f"{project}_dataset", save, rules
        )
    _report_skipped(skipped)
    typer.echo(f"saved {count} images in {target}")


@dataset_app.command("layouts")
def dataset_layouts() -> None:
    """List the layouts a dataset can have, built in and your own."""
    for entry in layout_library.list_layouts():
        name = f"{entry['name']} (your own)" if entry["custom"] else entry["name"]
        problem = entry.get("problem")
        typer.echo(
            f"{name}: {entry['description']}"
            if problem is None
            else f"{name} cannot be used: {problem}"
        )


@dataset_app.command("test")
def dataset_test(
    layout: Annotated[
        str, typer.Argument(help="Name of a layout, a .json layout file or a .py script.")
    ],
) -> None:
    """Try a layout on three made-up images, without Blender and without keeping files."""
    with _explained():
        if layout.endswith(".py"):
            _show_script_trial(dataset.try_layout(dataset.load_layout_script(Path(layout))))
        else:
            from_file = layout.endswith(".json")
            _show_preview(
                layout_library.preview(read_layout(Path(layout)) if from_file else layout)
            )


def _show_preview(shown: dict[str, Any]) -> None:
    typer.echo(f"blender renders: {', '.join(shown['renders'])}")
    typer.echo("the files it wrote:")
    for file in shown["files"]:
        typer.echo(f"  {file}")
    for file, content in shown["contents"].items():
        typer.echo(f"\n{file}:\n{content.rstrip()}")


def _show_script_trial(trial: dataset.Trial) -> None:
    typer.echo("the first render your script received:")
    typer.echo(trial.sample.model_dump_json(indent=2))
    typer.echo("the files it wrote:")
    for file in trial.files:
        typer.echo(f"  {file}")
    if trial.unsaved:
        typer.echo(f"images it did not save unchanged: {', '.join(trial.unsaved)}", err=True)
