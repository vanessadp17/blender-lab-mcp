import re
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ClientCapabilities, ElicitationCapability
from pydantic import BaseModel, Field

from blender_lab.bridge.client import BlenderClient
from blender_lab.bridge.snippets import build_call
from blender_lab.config import Settings

INSTRUCTIONS = """\
A project is a named .blend in its own folder. new_project starts an empty one in the projects
folder, or in another folder you name. It has no objects, lights or world, so add light before
rendering. When the open scene has objects the user is asked to save it first; if your client
cannot show that question the call fails, and you must ask the user yourself, then call again with
their answer in open_scene. Never choose for them."""

MODULE = "blender_lab.blender_side.project"
NAME = re.compile(r"[A-Za-z0-9_-]+(?: [A-Za-z0-9_-]+)*")
MAX_NAME = 64

OpenScene = Literal["save", "discard"]
AnyContext = Context[Any, Any, Any]


class KeepScene(BaseModel):
    choice: str = Field(
        title="The open project",
        json_schema_extra={"enum": ["save", "discard"], "enumNames": ["Save", "Don't save"]},
    )


class NameAndKeepScene(KeepScene):
    name: str = Field(default="", title="Project name", description="Needed to save")


def register(server: FastMCP, client: BlenderClient, settings: Settings) -> None:
    @server.tool()
    async def new_project(
        name: str,
        ctx: AnyContext,
        folder: str | None = None,
        open_scene: OpenScene | None = None,
    ) -> dict[str, Any]:
        """Start an empty project saved as <name>/<name>.blend in the projects folder.

        folder is an absolute path that replaces the projects folder for this project. An existing
        project is never replaced. The user is asked what to do with the scene that is open.
        open_scene is the user's own answer, only for clients that cannot show the question: save
        keeps the open scene, discard loses its unsaved changes.
        """
        path = _unused_path(name, folder, settings)
        await _leave_open_scene(ctx, client, settings, open_scene)
        # the scene that was just saved may have taken the name
        _unused_path(name, folder, settings)
        return _run(client, "new_project", path=str(path))


def _unused_path(name: str, folder: str | None, settings: Settings) -> Path:
    if len(name) > MAX_NAME or not NAME.fullmatch(name) or name.lower() == "untitled":
        raise ValueError(
            f"project name {name!r} must be letters, digits, dashes, underscores and single "
            f"spaces, at most {MAX_NAME} characters, and not untitled"
        )
    parent = settings.projects_dir if folder is None else Path(folder).expanduser()
    if not parent.is_absolute():
        raise ValueError(f"folder {folder!r} must be an absolute path")
    path = parent / name / f"{name}.blend"
    if path.exists():
        raise ValueError(f"project {name!r} already exists at {path}")
    return path


async def _leave_open_scene(
    ctx: AnyContext, client: BlenderClient, settings: Settings, answer: OpenScene | None
) -> None:
    scene = client.execute(build_call(MODULE, "current_project")).result
    if not scene["object_count"]:
        return
    name = ""
    choice: str | None = answer
    if ctx.session.check_client_capability(ClientCapabilities(elicitation=ElicitationCapability())):
        choice, name = await _ask(ctx, scene["name"])
    elif answer is None:
        raise ValueError(
            f"{_warning(scene['name'])} Ask the user whether to save it, then call again with "
            "open_scene set to save or discard. Nothing was changed."
        )
    if choice == "discard":
        return
    if scene["path"] is not None:
        _run(client, "save_project")
    elif name:
        _run(client, "save_project", path=str(_unused_path(name, None, settings)))
    else:
        raise ValueError("the open scene needs a name before it can be saved, nothing was changed")


async def _ask(ctx: AnyContext, open_name: str | None) -> tuple[str, str]:
    message = f"{_warning(open_name)} Save it before opening another project?"
    schema = NameAndKeepScene if open_name is None else KeepScene
    reply = await ctx.elicit(message, schema)
    if reply.action != "accept" or reply.data.choice not in {"save", "discard"}:
        raise ValueError("the user did not confirm, nothing was changed")
    return reply.data.choice, getattr(reply.data, "name", "")


def _warning(open_name: str | None) -> str:
    if open_name is None:
        return "The open scene has never been saved and will be lost."
    return f"The project {open_name!r} is open and may have unsaved changes."


def _run(client: BlenderClient, function: str, **arguments: str) -> dict[str, Any]:
    info = client.execute(build_call(MODULE, function, **arguments)).result
    if not Path(info["path"]).is_file():
        raise ValueError(f"blender reported {info['path']} but it is missing")
    return info
