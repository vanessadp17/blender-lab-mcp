import argparse
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from scripts.adr import repo_url
from scripts.check_conventions import HEADER

PYPROJECT = Path("pyproject.toml")
CHANGELOG = Path("CHANGELOG.md")
TITLE = re.compile(r"^chore\(release\): v(\d+\.\d+\.\d+)$")
SECTION_HEAD = re.compile(r"^## v(\d+\.\d+\.\d+) - ", re.MULTILINE)
COMMIT_LINK = re.compile(r"\]\(.+?/commit/([0-9a-f]{40})\)")
GROUPS = (("Features", {"feat"}), ("Fixes", {"fix", "perf"}))


@dataclass(frozen=True)
class Entry:
    sha: str
    subject: str


def _parse(subject: str) -> re.Match[str] | None:
    return HEADER.match(subject)


def _skipped(subject: str) -> bool:
    parsed = _parse(subject)
    if parsed is None:
        return False
    if parsed["type"] == "chore" and parsed["scope"] == "release":
        return True
    return (
        parsed["type"] == "docs"
        and parsed["scope"] == "adr"
        and parsed["subject"].startswith("mark ")
    )


def _version(text: str) -> tuple[int, int, int]:
    major, minor, patch = (int(part) for part in text.lstrip("v").split("."))
    return major, minor, patch


def next_version(
    current: str, entries: list[Entry], *, force_major: bool = False, force_patch: bool = False
) -> str:
    if not entries:
        raise ValueError("nothing to release")
    major, minor, patch = _version(current)
    if force_major:
        return f"{major + 1}.0.0"
    if force_patch:
        return f"{major}.{minor}.{patch + 1}"
    parsed = [m for e in entries if not _skipped(e.subject) and (m := _parse(e.subject))]
    if any(m["bang"] for m in parsed):
        return f"{major + 1}.0.0" if major > 0 else f"{major}.{minor + 1}.0"
    if any(m["type"] == "feat" for m in parsed):
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def _line(entry: Entry, repo: str) -> str:
    parsed = _parse(entry.subject)
    link = f"[{entry.sha[:7]}]({repo}/commit/{entry.sha})"
    if parsed is None:
        return f"- {entry.subject} ({link})"
    breaking = "BREAKING " if parsed["bang"] else ""
    scope = f"{parsed['scope']}: " if parsed["scope"] else ""
    return f"- {breaking}{scope}{parsed['subject']} ({link})"


def render_section(version: str, day: str, entries: list[Entry], repo: str) -> str:
    kept = [e for e in entries if not _skipped(e.subject)]
    grouped: dict[str, list[Entry]] = {name: [] for name, _ in GROUPS} | {"Other": []}
    for entry in kept:
        parsed = _parse(entry.subject)
        kind = parsed["type"] if parsed else None
        name = next((n for n, kinds in GROUPS if kind in kinds), "Other")
        grouped[name].append(entry)
    lines = [f"## v{version} - {day}"]
    for name, items in grouped.items():
        if items:
            lines += ["", f"### {name}", *(_line(e, repo) for e in items)]
    return "\n".join(lines) + "\n"


def prepend_changelog(existing: str, section: str) -> str:
    body = existing.removeprefix("# Changelog\n").lstrip("\n")
    return "# Changelog\n\n" + section + ("\n" + body if body else "")


def bump_pyproject(text: str, version: str) -> str:
    return re.sub(r'^version = ".*"$', f'version = "{version}"', text, count=1, flags=re.MULTILINE)


def _top_section(changelog: str) -> tuple[str, str] | None:
    match = SECTION_HEAD.search(changelog)
    if match is None:
        return None
    following = SECTION_HEAD.search(changelog, match.end())
    return match[1], changelog[match.start() : following.start() if following else None]


def check_release(title: str, pyproject: str, changelog: str, last_tag: str | None) -> list[str]:
    match = TITLE.match(title)
    if match is None:
        return [f"release PR title must be 'chore(release): vX.Y.Z', got {title!r}"]
    version = match[1]
    problems: list[str] = []
    declared = tomllib.loads(pyproject)["project"]["version"]
    if declared != version:
        problems.append(f"pyproject version is {declared}, title says {version}")
    top = _top_section(changelog)
    if top is None or top[0] != version:
        problems.append(f"top CHANGELOG section is not v{version}")
    if last_tag is not None and _version(version) <= _version(last_tag):
        problems.append(f"v{version} is not greater than the last tag {last_tag}")
    return problems


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def last_tag() -> str | None:
    tags = _git("tag", "--list", "v[0-9]*", "--sort=-v:refname").splitlines()
    return tags[0] if tags else None


def entries_since(tag: str | None) -> list[Entry]:
    revision = f"{tag}..HEAD" if tag else "HEAD"
    log = _git("log", "--no-merges", "--reverse", "--format=%H%x1f%s", revision)
    return [Entry(*line.split("\x1f", 1)) for line in log.splitlines() if line]


def prepare(*, dry_run: bool, force_major: bool, force_patch: bool) -> int:
    tag = last_tag()
    current = tomllib.loads(PYPROJECT.read_text())["project"]["version"]
    entries = entries_since(tag)
    version = next_version(current, entries, force_major=force_major, force_patch=force_patch)
    section = render_section(version, date.today().isoformat(), entries, repo_url())
    if not dry_run:
        PYPROJECT.write_text(bump_pyproject(PYPROJECT.read_text(), version))
        existing = CHANGELOG.read_text() if CHANGELOG.exists() else ""
        CHANGELOG.write_text(prepend_changelog(existing, section))
        subprocess.run(["uv", "lock"], check=True)
    print(f"chore(release): v{version}\n")
    print(section.split("\n", 2)[2])
    return 0


def check(title: str, *, verify_git: bool) -> int:
    changelog = CHANGELOG.read_text()
    problems = check_release(title, PYPROJECT.read_text(), changelog, last_tag())
    top = _top_section(changelog)
    if verify_git and top is not None:
        for sha in COMMIT_LINK.findall(top[1]):
            if subprocess.run(
                ["git", "cat-file", "-e", f"{sha}^{{commit}}"], check=False
            ).returncode:
                problems.append(f"changelog commit {sha[:7]} not found")
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--dry-run", action="store_true")
    bump = prep.add_mutually_exclusive_group()
    bump.add_argument("--major", action="store_true")
    bump.add_argument("--patch", action="store_true")
    chk = sub.add_parser("check")
    chk.add_argument("--title", required=True)
    chk.add_argument("--verify-git", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        return prepare(dry_run=args.dry_run, force_major=args.major, force_patch=args.patch)
    return check(args.title, verify_git=args.verify_git)


if __name__ == "__main__":
    raise SystemExit(main())
