from pathlib import Path

import pytest

from scripts.adr import check_dir, mark_adr, parse_adr, validate_adr, write_index

REPO = "https://github.com/acme/widget"
SHA_A = "a" * 40
SHA_B = "b" * 40
REAL_ADRS = Path(__file__).resolve().parents[2] / "docs" / "adr"


def write_adr(
    directory: Path,
    number: str = "0001",
    *,
    status: str = "Accepted",
    implemented: str = "No",
    commits: str = "none",
    title: str | None = None,
) -> Path:
    path = directory / f"{number}-sample.md"
    path.write_text(
        f"# {title or number + '. Sample'}\n\n"
        f"- Status: {status}\n- Date: 2026-12-07\n"
        f"- Implemented: {implemented}\n- Commits: {commits}\n\n"
        "## Context\n\nc\n\n## Decision\n\nd\n\n## Consequences\n\nq\n"
    )
    return path


def link(sha: str) -> str:
    return f"[{sha[:7]}]({REPO}/commit/{sha})"


def test_real_repo_adrs_are_valid_and_indexed() -> None:
    assert check_dir(REAL_ADRS) == []


def test_valid_directory_has_no_problems(tmp_path: Path) -> None:
    write_adr(tmp_path)
    write_index(tmp_path)
    assert check_dir(tmp_path) == []


def test_template_is_ignored(tmp_path: Path) -> None:
    (tmp_path / "0000-template.md").write_text("# NNNN. Title\n")
    write_adr(tmp_path)
    write_index(tmp_path)
    assert check_dir(tmp_path) == []


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "Maybe"},
        {"implemented": "Soon"},
        {"implemented": "Yes", "commits": "none"},
        {"implemented": "Partial", "commits": "none"},
        {"implemented": "No", "commits": link(SHA_A)},
        {"commits": "abc1234"},
        {"title": "0002. Wrong number"},
    ],
)
def test_invalid_adrs_are_reported(tmp_path: Path, fields: dict[str, str]) -> None:
    write_adr(tmp_path, **fields)
    write_index(tmp_path)
    assert check_dir(tmp_path) != []


def test_missing_section_is_reported(tmp_path: Path) -> None:
    path = write_adr(tmp_path)
    path.write_text(path.read_text().replace("## Consequences\n\nq\n", ""))
    write_index(tmp_path)
    assert any("Consequences" in problem for problem in check_dir(tmp_path))


def test_stale_index_is_reported(tmp_path: Path) -> None:
    write_adr(tmp_path)
    write_index(tmp_path)
    write_adr(tmp_path, implemented="Yes", commits=link(SHA_A))
    assert any("index" in problem for problem in check_dir(tmp_path))


def test_missing_index_is_reported(tmp_path: Path) -> None:
    write_adr(tmp_path)
    assert any("index" in problem for problem in check_dir(tmp_path))


def test_mark_sets_implemented_and_links_commits(tmp_path: Path) -> None:
    write_adr(tmp_path)
    write_index(tmp_path)

    mark_adr(tmp_path, "0001", "Yes", ["aaaaaaa"], repo_url=REPO, resolve=lambda _s: SHA_A)

    adr = parse_adr(next(tmp_path.glob("0001-*.md")))
    assert adr.implemented == "Yes"
    assert [c.sha for c in adr.commits] == [SHA_A]
    assert check_dir(tmp_path) == []
    assert link(SHA_A) in (tmp_path / "README.md").read_text()


def test_mark_appends_without_duplicates(tmp_path: Path) -> None:
    write_adr(tmp_path)
    write_index(tmp_path)
    shas = {"aaaaaaa": SHA_A, "bbbbbbb": SHA_B}

    mark_adr(tmp_path, "0001", "Partial", ["aaaaaaa"], repo_url=REPO, resolve=shas.__getitem__)
    mark_adr(
        tmp_path, "0001", "Yes", ["aaaaaaa", "bbbbbbb"], repo_url=REPO, resolve=shas.__getitem__
    )

    adr = parse_adr(next(tmp_path.glob("0001-*.md")))
    assert adr.implemented == "Yes"
    assert [c.sha for c in adr.commits] == [SHA_A, SHA_B]


def test_mark_rejects_unknown_adr(tmp_path: Path) -> None:
    write_adr(tmp_path)
    with pytest.raises(SystemExit):
        mark_adr(tmp_path, "0042", "Yes", ["a"], repo_url=REPO, resolve=lambda _s: SHA_A)


@pytest.mark.parametrize(
    ("status", "valid"), [("Accepted", True), ("Partly accepted", True), ("Partly", False)]
)
def test_a_decision_can_be_partly_accepted(tmp_path: Path, status: str, valid: bool) -> None:
    problems = validate_adr(parse_adr(write_adr(tmp_path, status=status)))
    assert (problems == []) is valid
