import pytest

from scripts.check_conventions import check_branch, check_commit_message, check_title


@pytest.mark.parametrize(
    "title",
    [
        "feat(camera): add device profiles",
        "fix: handle empty scene",
        "chore(release): v0.1.0",
        "feat(bridge)!: change request shape",
        "docs(adr): mark 0011 implemented",
        "build(deps): bump mcp from 1.30.0 to 1.31.0",
        "build(deps-dev): bump ruff from 0.17.5 to 0.17.6",
    ],
)
def test_valid_titles(title: str) -> None:
    assert check_title(title) == []


@pytest.mark.parametrize(
    "title",
    [
        "Added stuff",
        "feat add thing",
        "feature(camera): add thing",
        "feat(unknown): add thing",
        "feat(camera): Add thing",
        "feat(camera): add thing.",
        "feat(camera): " + "x" * 70,
        "feat(camera):add thing",
        "feat(camera): ",
    ],
)
def test_invalid_titles(title: str) -> None:
    assert check_title(title) != []


@pytest.mark.parametrize(
    "branch",
    ["feat/camera-profiles", "fix/empty-scene", "ci/reusable-workflows", "dependabot/uv/mcp-1.31"],
)
def test_valid_branches(branch: str) -> None:
    assert check_branch(branch) == []


@pytest.mark.parametrize(
    "branch", ["camera-profiles", "feature/x", "feat/Camera", "feat/with_underscore", "feat/"]
)
def test_invalid_branches(branch: str) -> None:
    assert check_branch(branch) != []


def test_dev_is_allowed_as_a_head_branch() -> None:
    assert check_branch("dev") == []


def test_commit_without_body_is_valid() -> None:
    assert check_commit_message("feat(cli): add serve command\n") == []


def test_commit_body_is_rejected() -> None:
    assert check_commit_message("feat(cli): add serve command\n\nlonger explanation\n") != []


def test_commit_body_is_allowed_for_breaking_changes() -> None:
    assert check_commit_message("feat(cli)!: rename serve\n\nuse run instead\n") == []


def test_commit_body_can_be_allowed_explicitly() -> None:
    message = "build(deps): bump x\n\nBumps x from 1 to 2.\n"
    assert check_commit_message(message, allow_body=True) == []


def test_comment_lines_from_git_are_ignored() -> None:
    assert (
        check_commit_message("fix: handle empty scene\n# Please enter the commit message\n") == []
    )


@pytest.mark.parametrize(
    "message",
    [
        "feat: add thing\n\nCo-Authored-By: Someone <a@b.c>\n",
        "feat: add thing generated with a tool\n",
        "fix: x\n\nGenerated with something\n",
    ],
)
def test_attribution_is_rejected_even_when_body_is_allowed(message: str) -> None:
    assert check_commit_message(message, allow_body=True) != []
