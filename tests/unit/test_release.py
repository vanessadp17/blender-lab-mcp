import subprocess
from pathlib import Path

import pytest

from scripts.release import (
    Entry,
    bump_pyproject,
    check_release,
    entries_since,
    last_tag,
    main,
    next_version,
    prepend_changelog,
    render_section,
)

REPO = "https://github.com/acme/widget"
SHA = "c" * 40


def entry(subject: str, sha: str = SHA) -> Entry:
    return Entry(sha=sha, subject=subject)


@pytest.mark.parametrize(
    ("current", "subjects", "expected"),
    [
        ("0.0.0", ["feat(camera): add profiles", "chore: initial commit"], "0.1.0"),
        ("0.1.0", ["fix(bridge): retry on refusal"], "0.1.1"),
        ("0.1.1", ["feat(cli): add flag", "fix: x"], "0.2.0"),
        ("0.2.0", ["feat(cli)!: rename serve"], "0.3.0"),
        ("1.2.3", ["feat(cli)!: rename serve", "feat: y"], "2.0.0"),
        ("1.2.3", ["feat: y"], "1.3.0"),
        ("0.1.0", ["build(deps): bump mcp"], "0.1.1"),
        ("0.1.0", ["docs: update readme", "test: add case"], "0.1.1"),
        ("0.1.0", ["Some unconventional subject"], "0.1.1"),
    ],
)
def test_next_version(current: str, subjects: list[str], expected: str) -> None:
    assert next_version(current, [entry(s) for s in subjects]) == expected


def test_next_version_requires_commits() -> None:
    with pytest.raises(ValueError, match="nothing to release"):
        next_version("0.1.0", [])


def test_release_and_adr_marker_commits_do_not_drive_bumps() -> None:
    subjects = ["chore(release): v0.2.0", "docs(adr): mark 0011 implemented"]
    assert next_version("0.2.0", [entry(s) for s in subjects]) == "0.2.1"


def test_next_version_can_force_major() -> None:
    assert next_version("0.4.2", [entry("fix: x")], force_major=True) == "1.0.0"


def test_next_version_can_force_patch() -> None:
    assert next_version("0.5.0", [entry("feat(cli): add setup")], force_patch=True) == "0.5.1"


def test_prepare_takes_the_patch_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "0.5.0"\n')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("scripts.release.last_tag", lambda: "v0.5.0")
    monkeypatch.setattr("scripts.release.entries_since", lambda _tag: [entry("feat: add setup")])
    monkeypatch.setattr("scripts.release.repo_url", lambda: REPO)

    assert main(["prepare", "--dry-run", "--patch"]) == 0
    assert capsys.readouterr().out.startswith("chore(release): v0.5.1\n")


def test_section_groups_entries_with_linked_hashes() -> None:
    section = render_section(
        "0.2.0",
        "2026-12-20",
        [
            entry("feat(camera): add device profiles", "a" * 40),
            entry("fix(bridge): retry on refused connection", "b" * 40),
            entry("ci: add reusable workflows", "d" * 40),
            entry("feat(cli)!: rename serve", "e" * 40),
        ],
        REPO,
    )
    assert section.startswith("## v0.2.0 - 2026-12-20\n")
    assert f"- camera: add device profiles ([aaaaaaa]({REPO}/commit/{'a' * 40}))" in section
    assert f"- bridge: retry on refused connection ([bbbbbbb]({REPO}/commit/{'b' * 40}))" in section
    assert f"- add reusable workflows ([ddddddd]({REPO}/commit/{'d' * 40}))" in section
    assert "BREAKING cli: rename serve" in section
    order = [section.index(h) for h in ("### Features", "### Fixes", "### Other")]
    assert order == sorted(order)


def test_section_leaves_out_release_and_adr_marker_commits() -> None:
    section = render_section(
        "0.2.0",
        "2026-12-20",
        [
            entry("fix: real change"),
            entry("chore(release): v0.1.0"),
            entry("docs(adr): mark 0003 implemented"),
        ],
        REPO,
    )
    assert "real change" in section
    assert "v0.1.0" not in section
    assert "mark 0003" not in section


def test_empty_groups_are_omitted() -> None:
    section = render_section("0.1.1", "2026-12-20", [entry("fix: x")], REPO)
    assert "### Fixes" in section
    assert "### Features" not in section
    assert "### Other" not in section


def test_prepend_changelog_puts_newest_first() -> None:
    first = prepend_changelog("", "## v0.1.0 - 2026-12-07\n\n### Other\n- x\n")
    second = prepend_changelog(first, "## v0.1.1 - 2026-12-08\n\n### Fixes\n- y\n")
    assert second.startswith("# Changelog\n")
    assert second.index("v0.1.1") < second.index("v0.1.0")


def test_bump_pyproject_changes_only_the_project_version() -> None:
    text = '[project]\nname = "x"\nversion = "0.0.0"\n\n[tool.other]\nversion = "9.9.9"\n'
    updated = bump_pyproject(text, "0.1.0")
    assert 'version = "0.1.0"' in updated
    assert 'version = "9.9.9"' in updated


CHANGELOG = "# Changelog\n\n## v0.2.0 - 2026-12-20\n\n### Fixes\n- x\n"
PYPROJECT = '[project]\nversion = "0.2.0"\n'
TITLE = "chore(release): v0.2.0"


def test_release_check_accepts_a_consistent_release() -> None:
    assert check_release(TITLE, PYPROJECT, CHANGELOG, "v0.1.0") == []


def test_release_check_accepts_the_first_release() -> None:
    assert check_release(TITLE, PYPROJECT, CHANGELOG, None) == []


@pytest.mark.parametrize(
    ("title", "pyproject", "changelog", "tag"),
    [
        ("feat: add thing", PYPROJECT, CHANGELOG, "v0.1.0"),
        ("chore(release): v0.3.0", PYPROJECT, CHANGELOG, "v0.1.0"),
        (TITLE, '[project]\nversion = "0.1.5"\n', CHANGELOG, "v0.1.0"),
        (TITLE, PYPROJECT, CHANGELOG.replace("v0.2.0", "v0.1.9"), "v0.1.0"),
        (TITLE, PYPROJECT, CHANGELOG, "v0.2.0"),
        (TITLE, PYPROJECT, CHANGELOG, "v0.3.0"),
    ],
)
def test_release_check_rejects_mismatches(
    title: str, pyproject: str, changelog: str, tag: str | None
) -> None:
    assert check_release(title, pyproject, changelog, tag) != []


def test_last_tag_is_found_when_the_tag_sits_on_an_unmerged_main_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)

    def git(*args: str) -> None:
        subprocess.run(["git", *args], check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("commit", "-q", "--allow-empty", "-m", "chore: initial commit")
    git("switch", "-q", "-c", "dev")
    git("commit", "-q", "--allow-empty", "-m", "feat: first")
    git("switch", "-q", "main")
    git("merge", "-q", "--no-ff", "dev", "-m", "chore(release): v0.1.0")
    git("tag", "v0.1.0")
    git("switch", "-q", "dev")
    git("commit", "-q", "--allow-empty", "-m", "fix: second")

    assert last_tag() == "v0.1.0"
    assert [e.subject for e in entries_since("v0.1.0")] == ["fix: second"]
