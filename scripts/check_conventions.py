import argparse
import re
import subprocess
import sys
from pathlib import Path

TYPES = (
    "feat",
    "fix",
    "docs",
    "style",
    "refactor",
    "perf",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
)
SCOPES = (
    "mcp",
    "bridge",
    "blender",
    "scene",
    "camera",
    "dataset",
    "assets",
    "cli",
    "config",
    "ci",
    "deps",
    "deps-dev",
    "release",
    "adr",
)
MAX_HEADER = 72
HEADER = re.compile(
    rf"^(?P<type>{'|'.join(TYPES)})(?:\((?P<scope>[a-z0-9-]+)\))?(?P<bang>!)?: (?P<subject>\S.*)$"
)
BRANCH = re.compile(rf"^(?:{'|'.join(TYPES)})/[a-z0-9]+(?:[-.][a-z0-9]+)*$")
EXEMPT_BRANCHES = ("dev",)
EXEMPT_PREFIXES = ("dependabot/",)
FORBIDDEN = ("co-authored-by:", "generated with", "anthropic.com")


def check_title(title: str) -> list[str]:
    match = HEADER.match(title)
    if match is None:
        return [f"not an angular header: {title!r}"]
    problems: list[str] = []
    if len(title) > MAX_HEADER:
        problems.append(f"header is {len(title)} characters, limit is {MAX_HEADER}")
    scope = match["scope"]
    if scope is not None and scope not in SCOPES:
        problems.append(f"unknown scope {scope!r}, use one of: {', '.join(SCOPES)}")
    subject = match["subject"]
    if not (subject[0].islower() or subject[0].isdigit()):
        problems.append("subject must start with a lowercase letter or digit")
    if subject.endswith("."):
        problems.append("subject must not end with a full stop")
    return problems


def check_branch(name: str) -> list[str]:
    if name in EXEMPT_BRANCHES or name.startswith(EXEMPT_PREFIXES):
        return []
    if BRANCH.match(name) is None:
        return [f"branch {name!r} must look like <type>/<kebab-description>"]
    return []


def check_commit_message(message: str, *, allow_body: bool = False) -> list[str]:
    lines = [line for line in message.splitlines() if not line.startswith("#")]
    header = lines[0] if lines else ""
    body = [line for line in lines[1:] if line.strip()]
    problems = check_title(header)
    if body and not allow_body and "!" not in header.split(":", 1)[0]:
        problems.append("commit has a body; bodies are only allowed for breaking changes")
    lowered = "\n".join(lines).lower()
    problems.extend(f"forbidden text {word!r}" for word in FORBIDDEN if word in lowered)
    return problems


def check_range(revision_range: str, *, headers_only: bool) -> list[str]:
    log = subprocess.run(
        ["git", "log", "--no-merges", "--format=%h%x1f%an%x1f%B%x1e", revision_range],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    problems: list[str] = []
    for record in filter(str.strip, log.split("\x1e")):
        short, author, message = record.strip("\n").split("\x1f", 2)
        lenient = headers_only or author.endswith("[bot]")
        problems.extend(
            f"{short}: {problem}" for problem in check_commit_message(message, allow_body=lenient)
        )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("title").add_argument("text")
    sub.add_parser("branch").add_argument("name")
    sub.add_parser("commit-msg").add_argument("file", type=Path)
    ranged = sub.add_parser("range")
    ranged.add_argument("revision_range")
    ranged.add_argument("--headers-only", action="store_true")
    args = parser.parse_args(argv)

    if args.command == "title":
        problems = check_title(args.text)
    elif args.command == "branch":
        problems = check_branch(args.name)
    elif args.command == "commit-msg":
        problems = check_commit_message(args.file.read_text())
    else:
        problems = check_range(args.revision_range, headers_only=args.headers_only)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
