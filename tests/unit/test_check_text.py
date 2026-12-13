from pathlib import Path

import pytest

from scripts.check_text import check_files, find_problems

ZWSP = "\U0000200b"
ZWJ = "\U0000200d"
BOM = "\U0000feff"
RLO = "\U0000202e"
NBSP = "\U000000a0"
SOFT_HYPHEN = "\U000000ad"
VARIATION = "\U0000fe0f"
LINE_SEP = "\U00002028"
EMOJI = "\U0001f600"
ROCKET = "\U0001f680"
HEART = "\U00002764"
CHECK = "\U00002705"
FLAG_PARTS = "\U0001f1fa\U0001f1f8"

FORBIDDEN = [
    ZWSP,
    ZWJ,
    BOM,
    RLO,
    NBSP,
    SOFT_HYPHEN,
    VARIATION,
    LINE_SEP,
    "\x00",
    "\x1b",
    EMOJI,
    ROCKET,
    HEART,
    CHECK,
    FLAG_PARTS,
]
ALLOWED = [
    "plain ascii\twith tabs\r\nand newlines\n",
    "caf\U000000e9 na\U000000efve \U000000fcber",
    "\U00002264 \U00002265 \U000000b1 \U000000d7 \U000000b0 \U00002192 \U000000a9 \U00002122",
    "\U000065e5\U0000672c\U00008a9e",
    "box \U00002500\U00002502\U0000251c",
]


@pytest.mark.parametrize("bad", FORBIDDEN)
def test_forbidden_characters_are_found(bad: str) -> None:
    assert find_problems(f"ok{bad}ok") != []


@pytest.mark.parametrize("good", ALLOWED)
def test_ordinary_text_is_accepted(good: str) -> None:
    assert find_problems(good) == []


def test_problem_reports_line_column_and_codepoint() -> None:
    (problem,) = find_problems(f"first\nsecond{ZWSP}\n")
    assert (problem.line, problem.column) == (2, 7)
    assert "U+200B" in str(problem)


def test_check_files_reports_path_and_skips_installed_and_binary(tmp_path: Path) -> None:
    good = tmp_path / "good.md"
    good.write_text("fine\n", encoding="utf-8")
    bad = tmp_path / "bad.md"
    bad.write_text(f"x{ZWSP}\n", encoding="utf-8")
    installed = tmp_path / ".venv" / "lib.py"
    installed.parent.mkdir()
    installed.write_text(f"x{ZWSP}\n", encoding="utf-8")
    binary = tmp_path / "image.png"
    binary.write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe\x00")

    problems = check_files([good, bad, installed, binary], root=tmp_path)

    assert len(problems) == 1
    assert str(bad) in problems[0]


def test_files_under_git_dir_are_checked_so_commit_messages_are_covered(tmp_path: Path) -> None:
    message = tmp_path / ".git" / "COMMIT_EDITMSG"
    message.parent.mkdir()
    message.write_text(f"feat: add thing {EMOJI}\n", encoding="utf-8")
    assert len(check_files([message], root=tmp_path)) == 1
