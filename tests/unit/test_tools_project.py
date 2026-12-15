import ast
import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from mcp.client.session import ClientSession
from mcp.server.fastmcp import FastMCP
from mcp.shared.context import RequestContext
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import ElicitRequestParams, ElicitResult, TextContent

from syren import __version__
from syren.projects import record_save
from tests.mcp_helpers import call, server_for, write_phone
from tests.unit.fake_blender import FakeBlender, error, ok

Answer = dict[str, Any] | str


class Scene:
    """Answers like the blender-side project module and writes the files it would write."""

    def __init__(
        self, path: Path | None = None, object_count: int = 0, origin: str | None = None
    ) -> None:
        self.path = path
        self.object_count = object_count
        self.origin = origin
        self.calls: list[str] = []

    def __call__(self, request: dict[str, Any]) -> list[bytes]:
        call_line = request["code"].splitlines()[-1]
        function, _, arguments = call_line.removeprefix("result = ").partition("(**")
        values: dict[str, Any] = ast.literal_eval(arguments.removesuffix(")"))
        self.calls.append(function)
        if function == "current_project":
            name = self.path.stem if self.path else None
            path = str(self.path) if self.path else None
            info = {"name": name, "path": path, "origin": self.origin}
            return ok({**info, "object_count": self.object_count})(request)
        if "path" in values:
            self.path = Path(values["path"])
        if "version" in values:
            assert values["version"] == __version__
            self.origin = self.origin or "created"
        assert self.path is not None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(b"blend")
        info = {"name": self.path.stem, "path": str(self.path), "blender_version": "5.3.0"}
        return ok({**info, "origin": self.origin})(request)


def converse(
    server: FastMCP, answer: Answer, tool: str, **arguments: Any
) -> tuple[bool, dict[str, Any], str, list[ElicitRequestParams]]:
    """Call a tool as a client that can show prompts. A str answer declines or cancels."""
    prompts: list[ElicitRequestParams] = []

    async def reply(
        context: RequestContext[ClientSession, Any], params: ElicitRequestParams
    ) -> ElicitResult:
        prompts.append(params)
        if isinstance(answer, str):
            return ElicitResult(action="decline" if answer == "decline" else "cancel")
        return ElicitResult(action="accept", content=answer)

    async def run() -> tuple[bool, dict[str, Any], str, list[ElicitRequestParams]]:
        async with create_connected_server_and_client_session(
            server._mcp_server, elicitation_callback=reply
        ) as session:
            outcome = await session.call_tool(tool, arguments)
            text = " ".join(c.text for c in outcome.content if isinstance(c, TextContent))
            return outcome.isError, outcome.structuredContent or {}, text, prompts

    return asyncio.run(run())


@pytest.fixture
def projects(tmp_path: Path) -> Path:
    return tmp_path / "projects"


@pytest.fixture
def shop(projects: Path) -> Path:
    return projects / "shop" / "shop.blend"


def test_new_project_gets_its_own_folder_under_the_projects_folder(
    tmp_path: Path, shop: Path
) -> None:
    scene = Scene()
    with FakeBlender(scene) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "new_project", name="shop")
    assert not failed
    assert (data["name"], data["path"]) == ("shop", str(shop))
    assert scene.calls == ["current_project", "new_project"]


def test_new_project_can_be_kept_in_another_folder(tmp_path: Path) -> None:
    folder = tmp_path / "elsewhere"
    with FakeBlender(Scene()) as fake:
        _, data = call(
            server_for(fake.port, tmp_path), "new_project", name="shop", folder=str(folder)
        )
    assert data["path"] == str(folder / "shop" / "shop.blend")


@pytest.mark.parametrize(
    "name",
    [
        "",
        "untitled",
        "Untitled",
        "../shop",
        "a/b",
        "a\\b",
        "C:shop",
        "shop.",
        " shop",
        "a  b",
        "a" * 65,
    ],
)
def test_new_project_refuses_a_bad_name_before_calling_blender(tmp_path: Path, name: str) -> None:
    scene = Scene()
    with FakeBlender(scene) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "new_project", name=name)
    assert failed
    assert scene.calls == []


def test_new_project_refuses_a_relative_folder(tmp_path: Path) -> None:
    scene = Scene()
    with FakeBlender(scene) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "new_project", name="shop", folder="somewhere"
        )
    assert failed
    assert scene.calls == []


def test_new_project_never_replaces_an_existing_one(tmp_path: Path, shop: Path) -> None:
    shop.parent.mkdir(parents=True)
    shop.write_bytes(b"precious")
    scene = Scene(object_count=3)
    with FakeBlender(scene) as fake:
        failed, _, text, prompts = converse(
            server_for(fake.port, tmp_path), {"choice": "discard"}, "new_project", name="shop"
        )
    assert failed
    assert "already exists" in text
    assert prompts == []
    assert scene.calls == []
    assert shop.read_bytes() == b"precious"


def test_the_user_is_asked_before_leaving_a_scene_with_objects(tmp_path: Path) -> None:
    scene = Scene(tmp_path / "old.blend", object_count=2)
    with FakeBlender(scene) as fake:
        failed, _, _, prompts = converse(
            server_for(fake.port, tmp_path), {"choice": "save"}, "new_project", name="shop"
        )
    assert not failed
    assert scene.calls == ["current_project", "save_project", "new_project"]
    assert (tmp_path / "old.blend").is_file()
    [prompt] = prompts
    assert "old" in prompt.message
    assert "unsaved" in prompt.message


def test_the_user_can_leave_without_saving(tmp_path: Path) -> None:
    scene = Scene(tmp_path / "old.blend", object_count=2)
    with FakeBlender(scene) as fake:
        failed, *_ = converse(
            server_for(fake.port, tmp_path), {"choice": "discard"}, "new_project", name="shop"
        )
    assert not failed
    assert scene.calls == ["current_project", "new_project"]


@pytest.mark.parametrize("answer", ["cancel", "decline", {"choice": "whatever"}])
def test_nothing_changes_when_the_user_does_not_confirm(tmp_path: Path, answer: Answer) -> None:
    scene = Scene(tmp_path / "old.blend", object_count=2)
    with FakeBlender(scene) as fake:
        failed, _, text, _ = converse(
            server_for(fake.port, tmp_path), answer, "new_project", name="shop"
        )
    assert failed
    assert "nothing was changed" in text
    assert scene.calls == ["current_project"]


def test_the_ai_cannot_answer_for_a_user_who_can_be_asked(tmp_path: Path) -> None:
    scene = Scene(tmp_path / "old.blend", object_count=2)
    with FakeBlender(scene) as fake:
        failed, _, _, prompts = converse(
            server_for(fake.port, tmp_path),
            "cancel",
            "new_project",
            name="shop",
            open_scene="discard",
        )
    assert failed
    assert len(prompts) == 1
    assert scene.calls == ["current_project"]


def test_a_never_saved_scene_is_saved_under_the_name_the_user_gives(
    tmp_path: Path, projects: Path
) -> None:
    scene = Scene(object_count=2)
    with FakeBlender(scene) as fake:
        failed, _, _, prompts = converse(
            server_for(fake.port, tmp_path),
            {"choice": "save", "name": "draft"},
            "new_project",
            name="shop",
        )
    assert not failed
    assert (projects / "draft" / "draft.blend").is_file()
    assert scene.calls == ["current_project", "save_project", "new_project"]
    assert "never been saved" in prompts[0].message


@pytest.mark.parametrize("name", ["", "../draft"])
def test_a_never_saved_scene_is_not_left_without_a_good_name(tmp_path: Path, name: str) -> None:
    scene = Scene(object_count=2)
    with FakeBlender(scene) as fake:
        failed, *_ = converse(
            server_for(fake.port, tmp_path),
            {"choice": "save", "name": name},
            "new_project",
            name="shop",
        )
    assert failed
    assert scene.calls == ["current_project"]


def test_the_open_scene_saved_under_the_new_name_is_not_replaced(
    tmp_path: Path, shop: Path
) -> None:
    scene = Scene(object_count=2)
    with FakeBlender(scene) as fake:
        failed, _, text, _ = converse(
            server_for(fake.port, tmp_path),
            {"choice": "save", "name": "shop"},
            "new_project",
            name="shop",
        )
    assert failed
    assert "already exists" in text
    assert shop.is_file()
    assert scene.calls == ["current_project", "save_project"]


def test_without_prompts_the_ai_is_told_to_ask_the_user(tmp_path: Path) -> None:
    scene = Scene(tmp_path / "old.blend", object_count=2)
    with FakeBlender(scene) as fake:
        server = server_for(fake.port, tmp_path)
        failed, _ = call(server, "new_project", name="shop")
        assert failed
        assert scene.calls == ["current_project"]
        failed, _ = call(server, "new_project", name="shop", open_scene="save")
    assert not failed
    assert scene.calls[1:] == ["current_project", "save_project", "new_project"]


def test_without_prompts_the_open_scene_can_be_discarded(tmp_path: Path) -> None:
    scene = Scene(tmp_path / "old.blend", object_count=2)
    with FakeBlender(scene) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "new_project", name="shop", open_scene="discard"
        )
    assert not failed
    assert scene.calls == ["current_project", "new_project"]


def test_without_prompts_a_never_saved_scene_cannot_be_saved_unnamed(tmp_path: Path) -> None:
    scene = Scene(object_count=2)
    with FakeBlender(scene) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "new_project", name="shop", open_scene="save"
        )
    assert failed
    assert scene.calls == ["current_project"]


def test_a_failed_save_stops_the_switch(tmp_path: Path) -> None:
    scene = Scene(tmp_path / "old.blend", object_count=2)

    def respond(request: dict[str, Any]) -> list[bytes]:
        failing = "result = save_project" in request["code"]
        return error("disk full")(request) if failing else scene(request)

    with FakeBlender(respond) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "new_project", name="shop", open_scene="save"
        )
    assert failed
    assert scene.calls == ["current_project"]


def test_new_project_fails_when_the_file_is_not_on_disk(tmp_path: Path, shop: Path) -> None:
    scene = {"name": None, "path": None, "object_count": 0}
    with FakeBlender(ok({**scene, "name": "shop", "path": str(shop)})) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "new_project", name="shop")
    assert failed


def write_blend(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"precious")
    return path


def test_open_project_finds_a_project_by_name(tmp_path: Path, shop: Path) -> None:
    write_blend(shop)
    scene = Scene()
    with FakeBlender(scene) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "open_project", project="shop")
    assert not failed
    assert (data["name"], data["path"]) == ("shop", str(shop))
    assert scene.calls == ["current_project", "open_project"]


def test_open_project_takes_the_path_of_any_blend_file(tmp_path: Path) -> None:
    path = write_blend(tmp_path / "v1.2 office.blend")
    with FakeBlender(Scene()) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "open_project", project=str(path))
    assert not failed
    assert data["path"] == str(path)


def test_open_project_asks_before_leaving_the_open_scene(tmp_path: Path, shop: Path) -> None:
    write_blend(shop)
    scene = Scene(tmp_path / "old.blend", object_count=2)
    with FakeBlender(scene) as fake:
        server = server_for(fake.port, tmp_path)
        failed, *_ = converse(server, "cancel", "open_project", project="shop")
        assert failed
        assert scene.calls == ["current_project"]
        failed, *_ = converse(server, {"choice": "save"}, "open_project", project="shop")
    assert not failed
    assert scene.calls[1:] == ["current_project", "save_project", "open_project"]


def test_open_project_names_the_projects_there_are(
    tmp_path: Path, projects: Path, shop: Path
) -> None:
    write_blend(shop)
    write_blend(projects / "office" / "office.blend")
    write_blend(projects / "office" / "office_old.blend")
    scene = Scene(object_count=2)
    with FakeBlender(scene) as fake:
        failed, _, text, prompts = converse(
            server_for(fake.port, tmp_path), "cancel", "open_project", project="ship"
        )
    assert failed
    assert "office, shop" in text
    assert prompts == []
    assert scene.calls == []


@pytest.mark.parametrize("project", ["../shop", "shop.blend", "", "/nowhere/shop.blend"])
def test_open_project_refuses_what_is_not_a_project(tmp_path: Path, project: str) -> None:
    scene = Scene()
    with FakeBlender(scene) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "open_project", project=project)
    assert failed
    assert scene.calls == []


def test_save_project_saves_in_place(tmp_path: Path, shop: Path) -> None:
    scene = Scene(shop, object_count=1)
    with FakeBlender(scene) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "save_project")
    assert not failed
    assert (data["name"], data["path"]) == ("shop", str(shop))
    assert "result = save_project(**{})" in fake.requests[-1]["code"]


def test_save_project_names_a_scene_that_was_never_saved(tmp_path: Path, shop: Path) -> None:
    with FakeBlender(Scene(object_count=1)) as fake:
        server = server_for(fake.port, tmp_path)
        failed, _ = call(server, "save_project")
        assert failed
        failed, data = call(server, "save_project", name="shop")
    assert not failed
    assert (data["name"], data["path"]) == ("shop", str(shop))


def test_save_project_accepts_the_name_it_already_has(tmp_path: Path, shop: Path) -> None:
    scene = Scene(write_blend(shop), object_count=1)
    with FakeBlender(scene) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "save_project", name="shop")
    assert not failed
    assert "result = save_project(**{})" in fake.requests[-1]["code"]


def test_save_project_never_replaces_another_project(
    tmp_path: Path, projects: Path, shop: Path
) -> None:
    write_blend(shop)
    scene = Scene(projects / "desk" / "desk.blend", object_count=1)
    with FakeBlender(scene) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), "save_project", name="shop")
    assert failed
    assert scene.calls == ["current_project"]
    assert shop.read_bytes() == b"precious"


def test_save_project_needs_a_name_to_use_another_folder(tmp_path: Path, shop: Path) -> None:
    scene = Scene(shop, object_count=1)
    with FakeBlender(scene) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "save_project", folder=str(tmp_path / "elsewhere")
        )
    assert failed
    assert scene.calls == []


def test_the_project_tools_return_the_origin(tmp_path: Path, shop: Path) -> None:
    with FakeBlender(Scene()) as fake:
        server = server_for(fake.port, tmp_path)
        calls = [("new_project", {"name": "shop"}), ("save_project", {})]
        for tool, arguments in [*calls, ("open_project", {"project": "shop"})]:
            assert call(server, tool, **arguments)[1]["origin"] == "created"


def test_saving_under_a_new_name_marks_the_project(tmp_path: Path) -> None:
    with FakeBlender(Scene(tmp_path / "office.blend")) as fake:
        _, data = call(server_for(fake.port, tmp_path), "save_project", name="shop")
    assert data["origin"] is not None


def test_saving_in_place_does_not_mark_the_file(tmp_path: Path) -> None:
    with FakeBlender(Scene(tmp_path / "office.blend")) as fake:
        _, data = call(server_for(fake.port, tmp_path), "save_project")
    assert data["origin"] is None


def test_setting_a_default_profile_marks_the_file(tmp_path: Path, shop: Path) -> None:
    write_phone(tmp_path)
    with FakeBlender(Scene(shop)) as fake:
        _, data = call(server_for(fake.port, tmp_path), "save_project", default_profile="phone_one")
    assert data["origin"] is not None


def read_manifest(blend: Path) -> dict[str, Any]:
    return json.loads((blend.parent / "manifest.json").read_text(encoding="utf-8"))


def test_a_project_remembers_its_default_profile(tmp_path: Path, shop: Path) -> None:
    write_phone(tmp_path)
    with FakeBlender(Scene()) as fake:
        server = server_for(fake.port, tmp_path)
        _, created = call(server, "new_project", name="shop", default_profile="phone_one")
        call(server, "save_project")
        failed, opened = call(server, "open_project", project="shop")
    assert not failed
    assert created["manifest"]["default_profile"] == "phone_one"
    assert opened["manifest"] == created["manifest"] == read_manifest(shop)


def test_save_project_can_set_the_default_profile(tmp_path: Path, shop: Path) -> None:
    write_phone(tmp_path)
    with FakeBlender(Scene(shop)) as fake:
        call(server_for(fake.port, tmp_path), "save_project", default_profile="phone_one")
    assert read_manifest(shop)["default_profile"] == "phone_one"


def test_saving_under_a_new_name_copies_the_default_profile(
    tmp_path: Path, projects: Path, shop: Path
) -> None:
    write_phone(tmp_path)
    with FakeBlender(Scene(shop)) as fake:
        server = server_for(fake.port, tmp_path)
        call(server, "save_project", default_profile="phone_one")
        failed, _ = call(server, "save_project", name="copy")
    assert not failed
    copy = read_manifest(projects / "copy" / "copy.blend")
    assert (copy["name"], copy["default_profile"]) == ("copy", "phone_one")


@pytest.mark.parametrize(("tool", "extra"), [("new_project", {"name": "x"}), ("save_project", {})])
def test_an_unknown_default_profile_is_refused_before_calling_blender(
    tmp_path: Path, tool: str, extra: dict[str, str]
) -> None:
    scene = Scene(object_count=1)
    with FakeBlender(scene) as fake:
        failed, _ = call(server_for(fake.port, tmp_path), tool, default_profile="ghost", **extra)
    assert failed
    assert scene.calls == []


def test_saving_from_the_prompt_writes_a_manifest(tmp_path: Path, projects: Path) -> None:
    with FakeBlender(Scene(object_count=1)) as fake:
        converse(
            server_for(fake.port, tmp_path),
            {"choice": "save", "name": "draft"},
            "new_project",
            name="shop",
        )
    assert read_manifest(projects / "draft" / "draft.blend")["name"] == "draft"


def test_a_broken_manifest_does_not_stop_opening_or_saving(tmp_path: Path, shop: Path) -> None:
    write_blend(shop)
    manifest = shop.parent / "manifest.json"
    manifest.write_text("{broken")
    with FakeBlender(Scene()) as fake:
        server = server_for(fake.port, tmp_path)
        for tool, arguments in (("open_project", {"project": "shop"}), ("save_project", {})):
            failed, data = call(server, tool, **arguments)
            assert not failed
            assert data["manifest"] is None
            assert "manifest.json" in data["manifest_error"]
    assert manifest.read_text() == "{broken"


def test_a_loose_file_has_no_manifest(tmp_path: Path) -> None:
    path = write_blend(tmp_path / "office.blend")
    with FakeBlender(Scene()) as fake:
        server = server_for(fake.port, tmp_path)
        _, opened = call(server, "open_project", project=str(path))
        _, saved = call(server, "save_project")
    assert opened["manifest"] is None
    assert saved["manifest"] is None
    assert "manifest_error" not in saved
    assert not (tmp_path / "manifest.json").exists()


@pytest.mark.parametrize("tool", ["new_project", "open_project", "save_project"])
def test_project_tools_are_described_and_in_the_instructions(tool: str, tmp_path: Path) -> None:
    server = server_for(1, tmp_path)
    tools = {t.name: t.description for t in asyncio.run(server.list_tools())}
    assert tools[tool]
    assert tool in (server.instructions or "")


@pytest.mark.parametrize("origin", [None, "edited"])
def test_only_a_file_that_syren_changed_gets_a_manifest_when_saved_in_place(
    tmp_path: Path, shop: Path, origin: str | None
) -> None:
    with FakeBlender(Scene(write_blend(shop), origin=origin)) as fake:
        failed, data = call(server_for(fake.port, tmp_path), "save_project")
    assert not failed
    assert (data["manifest"] is not None) is (origin is not None)
    assert (shop.parent / "manifest.json").exists() is (origin is not None)


@pytest.mark.parametrize("origin", [None, "edited"])
def test_leaving_a_file_with_save_follows_the_same_rule(
    tmp_path: Path, shop: Path, origin: str | None
) -> None:
    scene = Scene(write_blend(shop), object_count=1, origin=origin)
    with FakeBlender(scene) as fake:
        failed, *_ = converse(
            server_for(fake.port, tmp_path), {"choice": "save"}, "new_project", name="other"
        )
    assert not failed
    assert scene.calls == ["current_project", "save_project", "new_project"]
    assert (shop.parent / "manifest.json").exists() is (origin is not None)


def test_an_older_project_keeps_its_manifest_when_saved_untouched(
    tmp_path: Path, shop: Path
) -> None:
    record_save(write_blend(shop), "5.2.0")
    before = read_manifest(shop)
    with FakeBlender(Scene(shop)) as fake:
        _, data = call(server_for(fake.port, tmp_path), "save_project")
    assert data["manifest"] == before == read_manifest(shop)
