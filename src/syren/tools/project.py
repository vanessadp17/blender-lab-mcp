from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ClientCapabilities, ElicitationCapability
from pydantic import BaseModel, Field

from syren import __version__, profiles, projects
from syren.bridge.client import BlenderClient
from syren.bridge.snippets import build_call
from syren.config import Settings

INSTRUCTIONS = """\
A project is a named .blend in its own folder. new_project starts an empty one in the projects
folder, or in another folder you name. It has no objects, lights or world, so add light before
rendering. open_project goes back to one by name, or opens any .blend by its path, and
save_project saves the open scene, under a name if it has none yet. When a new or opened project
would replace a scene that has objects, the user is asked to save it first. If your client cannot
show that question the call fails, and you must ask the user yourself, then call again with their
answer in open_scene. Never choose for them. A project can remember a default_profile, which is
in the manifest these tools return: use it for create_camera unless the user names another."""

MODULE = "syren.blender_side.project"

OpenScene = Literal["save", "discard"]
AnyContext = Context[Any, Any, Any]


class KeepScene(BaseModel):
    choice: str = Field(
        title="The open project",
        json_schema_extra={"enum": ["save", "discard"], "enumNames": ["Save", "Don't save"]},
    )


class NameAndKeepScene(KeepScene):
    name: str = Field(default="", title="Project name", description="Needed to save")


def register(
    server: FastMCP, client: BlenderClient, settings: Settings, profiles_dir: Path
) -> None:
    @server.tool()
    async def new_project(
        name: str,
        ctx: AnyContext,
        folder: str | None = None,
        default_profile: str | None = None,
        open_scene: OpenScene | None = None,
    ) -> dict[str, Any]:
        """Start an empty project saved as <name>/<name>.blend in the projects folder.

        folder is an absolute path that replaces the projects folder for this project. An existing
        project is never replaced. default_profile is the device profile its cameras should use. The
        user is asked what to do with the scene that is open.
        open_scene is the user's own answer, only for clients that cannot show the question: save
        keeps the open scene, discard loses its unsaved changes.
        """
        path = _refuse_existing(_project_path(name, folder, settings))
        _check_profile(default_profile, profiles_dir)
        await _leave_open_scene(ctx, client, settings, open_scene)
        # the scene that was just saved may have taken the name
        _refuse_existing(path)
        info = _run(client, "new_project", path=str(path), version=__version__)
        return _record(info, default_profile)

    @server.tool()
    async def open_project(
        project: str, ctx: AnyContext, open_scene: OpenScene | None = None
    ) -> dict[str, Any]:
        """Open a project by its name, or any .blend file by its absolute path.

        Scripts stored in the file do not run. The user is asked what to do with the scene that is
        open. open_scene is the user's own answer, only for clients that cannot show the question:
        save keeps the open scene, discard loses its unsaved changes.

        origin is created when syren made the file, edited when it changed a file that was there
        before, and null for a normal Blender file.
        """
        path = _existing_path(project, settings)
        await _leave_open_scene(ctx, client, settings, open_scene)
        info = _run(client, "open_project", path=str(path))
        return _with_manifest(info, lambda: projects.load_manifest(Path(info["path"])))

    @server.tool()
    def save_project(
        name: str | None = None, folder: str | None = None, default_profile: str | None = None
    ) -> dict[str, Any]:
        """Save the open scene in place, or as <name>/<name>.blend in the projects folder.

        A scene that was never saved needs a name. folder is an absolute path that replaces the
        projects folder. Another existing project is never replaced. default_profile changes the
        device profile the project remembers; leave it out to keep the current one.
        A file that syren never changed is saved in place without a manifest.
        """
        if name is None and folder is not None:
            raise ValueError("folder needs a name to save under")
        target = None if name is None else _project_path(name, folder, settings)
        _check_profile(default_profile, profiles_dir)
        open_path = _open_scene(client)["path"]
        if target is None and open_path is None:
            raise ValueError("the open scene was never saved, give it a name")
        source = None if open_path is None else Path(open_path)
        if target is None or target == source:
            return _save_in_place(client, default_profile)
        info = _save_as(client, _refuse_existing(target))
        return _record(info, default_profile, copied_from=source)


def _check_profile(slug: str | None, profiles_dir: Path) -> None:
    if slug is not None:
        profiles.load_profile(profiles_dir, slug)


def _project_path(name: str, folder: str | None, settings: Settings) -> Path:
    projects.check_name("project", name)
    if name.lower() == "untitled":
        raise ValueError("a project cannot be named untitled")
    parent = settings.projects_dir if folder is None else Path(folder).expanduser()
    if not parent.is_absolute():
        raise ValueError(f"folder {folder!r} must be an absolute path")
    return parent / name / f"{name}.blend"


def _refuse_existing(path: Path) -> Path:
    if path.exists():
        raise ValueError(f"project {path.stem!r} already exists at {path}")
    return path


def _existing_path(project: str, settings: Settings) -> Path:
    if project.lower().endswith(".blend"):
        path = Path(project).expanduser()
        if not path.is_absolute():
            raise ValueError(f"{project!r} must be an absolute path, or a project name")
    else:
        path = _project_path(project, None, settings)
    if not path.is_file():
        found = settings.projects_dir.glob("*/*.blend")
        names = sorted(p.stem for p in found if p.stem == p.parent.name)
        raise ValueError(f"{path} does not exist, projects: {', '.join(names) or 'none yet'}")
    return path


def _open_scene(client: BlenderClient) -> dict[str, Any]:
    return client.execute(build_call(MODULE, "current_project")).result


async def _leave_open_scene(
    ctx: AnyContext, client: BlenderClient, settings: Settings, answer: OpenScene | None
) -> None:
    scene = _open_scene(client)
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
        _save_in_place(client)
    elif name:
        path = _refuse_existing(_project_path(name, None, settings))
        _record(_save_as(client, path))
    else:
        raise ValueError(
            "the open scene needs a name, save it with save_project first, nothing was changed"
        )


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


def _save_as(client: BlenderClient, path: Path) -> dict[str, Any]:
    return _run(client, "save_project", path=str(path), version=__version__)


def _save_in_place(client: BlenderClient, default_profile: str | None = None) -> dict[str, Any]:
    # a default profile makes the file a syren project, a save alone does not
    mark = {} if default_profile is None else {"version": __version__}
    info = _run(client, "save_project", **mark)
    if info["origin"] is None:
        return _with_manifest(info, lambda: projects.load_manifest(Path(info["path"])))
    return _record(info, default_profile)


def _run(client: BlenderClient, function: str, **arguments: str) -> dict[str, Any]:
    info = client.execute(build_call(MODULE, function, **arguments)).result
    if not Path(info["path"]).is_file():
        raise ValueError(f"blender reported {info['path']} but it is missing")
    return info


def _record(
    info: dict[str, Any], default_profile: str | None = None, copied_from: Path | None = None
) -> dict[str, Any]:
    return _with_manifest(
        info,
        lambda: projects.record_save(
            Path(info["path"]), info["blender_version"], default_profile, copied_from
        ),
    )


def _with_manifest(
    info: dict[str, Any], manifest: Callable[[], projects.Manifest | None]
) -> dict[str, Any]:
    try:
        found = manifest()
    except (OSError, ValueError) as exc:
        return {**info, "manifest": None, "manifest_error": str(exc)}
    return {**info, "manifest": found and found.model_dump(mode="json")}
