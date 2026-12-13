import argparse
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ADR_DIR = Path("docs/adr")
STATUS = re.compile(r"^(Accepted|Partly accepted|Deprecated|Superseded by \d{4})$")
IMPLEMENTED = ("No", "Partial", "Yes")
SECTIONS = ("Context", "Decision", "Consequences")
TITLE = re.compile(r"^# (\d{4})\. (.+)$", re.MULTILINE)
FIELD = r"^- {name}: (.*)$"
LINK = re.compile(r"^\[(?P<short>[0-9a-f]{7})\]\((?P<repo>.+)/commit/(?P<sha>[0-9a-f]{40})\)$")
PREAMBLE = (
    "# Architecture decision records\n\n"
    "Status is Accepted, Partly accepted, Superseded by NNNN, or Deprecated. "
    "Implemented is No, Partial or Yes. "
    "Commit hashes are added after the implementing commits land on dev.\n\n"
    "| # | Title | Status | Implemented | Commits |\n|---|---|---|---|---|\n"
)


@dataclass(frozen=True)
class Commit:
    sha: str
    repo: str

    def __str__(self) -> str:
        return f"[{self.sha[:7]}]({self.repo}/commit/{self.sha})"


@dataclass(frozen=True)
class Adr:
    path: Path
    number: str
    heading_number: str | None
    title: str
    status: str
    date: str
    implemented: str
    commits: list[Commit]
    malformed_commits: list[str]
    text: str

    @property
    def commits_cell(self) -> str:
        return ", ".join(str(c) for c in self.commits) or "none"


def _field(text: str, name: str) -> str:
    match = re.search(FIELD.format(name=name), text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def parse_adr(path: Path) -> Adr:
    text = path.read_text()
    heading = TITLE.search(text)
    raw_commits = _field(text, "Commits")
    commits: list[Commit] = []
    malformed: list[str] = []
    if raw_commits and raw_commits != "none":
        for part in raw_commits.split(", "):
            match = LINK.match(part.strip())
            if match is None or match["short"] != match["sha"][:7]:
                malformed.append(part)
            else:
                commits.append(Commit(match["sha"], match["repo"]))
    return Adr(
        path=path,
        number=path.name[:4],
        heading_number=heading[1] if heading else None,
        title=heading[2] if heading else "",
        status=_field(text, "Status"),
        date=_field(text, "Date"),
        implemented=_field(text, "Implemented"),
        commits=commits,
        malformed_commits=malformed,
        text=text,
    )


def adr_paths(directory: Path) -> list[Path]:
    return sorted(p for p in directory.glob("[0-9][0-9][0-9][0-9]-*.md") if p.name[:4] != "0000")


def validate_adr(adr: Adr) -> list[str]:
    name = adr.path.name
    problems: list[str] = []
    if adr.heading_number != adr.number:
        problems.append(f"{name}: heading number does not match the file name")
    if not STATUS.match(adr.status):
        problems.append(f"{name}: invalid status {adr.status!r}")
    try:
        date.fromisoformat(adr.date)
    except ValueError:
        problems.append(f"{name}: invalid date {adr.date!r}")
    if adr.implemented not in IMPLEMENTED:
        problems.append(f"{name}: Implemented must be one of {', '.join(IMPLEMENTED)}")
    problems.extend(f"{name}: malformed commit reference {m!r}" for m in adr.malformed_commits)
    if adr.implemented in {"Partial", "Yes"} and not adr.commits:
        problems.append(f"{name}: Implemented is {adr.implemented} but no commits are listed")
    if adr.implemented == "No" and (adr.commits or adr.malformed_commits):
        problems.append(f"{name}: Implemented is No but commits are listed")
    problems.extend(
        f"{name}: missing section {section}"
        for section in SECTIONS
        if f"\n## {section}\n" not in adr.text
    )
    return problems


def render_index(adrs: list[Adr]) -> str:
    rows = [
        f"| [{a.number}]({a.path.name}) | {a.title} | {a.status} | {a.implemented} "
        f"| {a.commits_cell} |"
        for a in sorted(adrs, key=lambda a: a.number)
    ]
    return PREAMBLE + "\n".join(rows) + "\n"


def _git_has_commit(sha: str) -> bool:
    result = subprocess.run(
        ["git", "cat-file", "-e", f"{sha}^{{commit}}"], capture_output=True, check=False
    )
    return result.returncode == 0


def check_dir(directory: Path, *, verify_git: bool = False) -> list[str]:
    adrs = [parse_adr(p) for p in adr_paths(directory)]
    problems = [problem for adr in adrs for problem in validate_adr(adr)]
    index = directory / "README.md"
    if not index.exists() or index.read_text() != render_index(adrs):
        problems.append("index README.md is missing or out of date: run adr.py index")
    if verify_git:
        problems.extend(
            f"{adr.path.name}: commit {c.sha[:7]} not found in this repository"
            for adr in adrs
            for c in adr.commits
            if not _git_has_commit(c.sha)
        )
    return problems


def mark_adr(
    directory: Path,
    number: str,
    implemented: str,
    shas: list[str],
    *,
    repo_url: str,
    resolve: Callable[[str], str],
) -> None:
    matches = list(directory.glob(f"{number}-*.md"))
    if len(matches) != 1:
        raise SystemExit(f"no ADR numbered {number} in {directory}")
    adr = parse_adr(matches[0])
    commits = list(adr.commits)
    for sha in map(resolve, shas):
        if sha not in {c.sha for c in commits}:
            commits.append(Commit(sha, repo_url))
    cell = ", ".join(str(c) for c in commits) or "none"
    text = re.sub(
        FIELD.format(name="Implemented"),
        f"- Implemented: {implemented}",
        adr.text,
        flags=re.MULTILINE,
    )
    text = re.sub(
        FIELD.format(name="Commits"), lambda _m: f"- Commits: {cell}", text, flags=re.MULTILINE
    )
    adr.path.write_text(text)
    write_index(directory)


def write_index(directory: Path) -> None:
    adrs = [parse_adr(p) for p in adr_paths(directory)]
    (directory / "README.md").write_text(render_index(adrs))


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def repo_url() -> str:
    remote = _git("remote", "get-url", "origin")
    remote = re.sub(r"^git@([^:]+):", r"https://\1/", remote)
    return re.sub(r"\.git$", "", remote)


def resolve_landed(sha: str, branch: str) -> str:
    full = _git("rev-parse", "--verify", f"{sha}^{{commit}}")
    landed = subprocess.run(
        ["git", "merge-base", "--is-ancestor", full, branch], check=False
    ).returncode
    if landed != 0:
        raise SystemExit(f"{sha} has not landed on {branch}; fetch, or wait for the merge")
    return full


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", type=Path, default=ADR_DIR)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check")
    check.add_argument("--verify-git", action="store_true")
    sub.add_parser("index")
    mark = sub.add_parser("mark")
    mark.add_argument("number")
    mark.add_argument("--implemented", choices=("Partial", "Yes"), required=True)
    mark.add_argument("--commit", action="append", required=True, dest="commits")
    mark.add_argument("--branch", default="origin/dev")
    args = parser.parse_args(argv)

    if args.command == "check":
        problems = check_dir(args.dir, verify_git=args.verify_git)
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1 if problems else 0
    if args.command == "index":
        write_index(args.dir)
        return 0
    mark_adr(
        args.dir,
        args.number,
        args.implemented,
        args.commits,
        repo_url=repo_url(),
        resolve=lambda sha: resolve_landed(sha, args.branch),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
