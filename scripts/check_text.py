import argparse
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

EXCLUDED_DIRS = ("vendor", ".venv")
ALLOWED_CONTROLS = ("\t", "\n", "\r")
EMOJI_RANGES = (
    (0x231A, 0x231B),
    (0x23E9, 0x23FA),
    (0x2600, 0x27BF),
    (0x2B50, 0x2B55),
    (0x1F000, 0x1FAFF),
)
VARIATION_RANGES = ((0xFE00, 0xFE0F), (0xE0100, 0xE01EF))


@dataclass(frozen=True)
class Problem:
    line: int
    column: int
    reason: str
    codepoint: int

    def __str__(self) -> str:
        return f"{self.line}:{self.column}: U+{self.codepoint:04X} {self.reason}"


CATEGORY_REASONS = {
    "Cf": "invisible format character",
    "Zl": "line or paragraph separator",
    "Zp": "line or paragraph separator",
}


def _in(codepoint: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    return any(low <= codepoint <= high for low, high in ranges)


def _reason(char: str) -> str | None:
    codepoint = ord(char)
    category = unicodedata.category(char)
    if category == "Cc" and char not in ALLOWED_CONTROLS:
        return "control character"
    if category in CATEGORY_REASONS:
        return CATEGORY_REASONS[category]
    if category == "Zs" and char != " ":
        return "unusual space"
    if _in(codepoint, VARIATION_RANGES):
        return "variation selector"
    if _in(codepoint, EMOJI_RANGES):
        return "emoji or pictograph"
    return None


def find_problems(text: str) -> list[Problem]:
    problems: list[Problem] = []
    for line_number, line in enumerate(text.split("\n"), start=1):
        for column, char in enumerate(line, start=1):
            reason = _reason(char)
            if reason is not None:
                problems.append(Problem(line_number, column, reason, ord(char)))
    return problems


def check_files(paths: list[Path], root: Path) -> list[str]:
    root = root.resolve()
    messages: list[str] = []
    for path in paths:
        resolved = path.resolve()
        try:
            relative = resolved.relative_to(root)
        except ValueError:
            relative = resolved
        if relative.parts and relative.parts[0] in EXCLUDED_DIRS:
            continue
        try:
            text = resolved.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        messages.extend(f"{path}:{problem}" for problem in find_problems(text))
    return messages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--stdin", metavar="LABEL", help="also check stdin, reported as LABEL")
    args = parser.parse_args(argv)

    messages = check_files(args.files, root=Path.cwd())
    if args.stdin:
        messages.extend(f"{args.stdin}:{p}" for p in find_problems(sys.stdin.read()))
    for message in messages:
        print(message, file=sys.stderr)
    return 1 if messages else 0


if __name__ == "__main__":
    raise SystemExit(main())
