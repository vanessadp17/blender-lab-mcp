import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import IO

import pytest
from PIL import Image

from syren.dataset import state
from syren.dataset.dataset import add_render, default_layout, export
from syren.dataset.state import Rules, load_state

HOLD = """
import sys, time
from pathlib import Path
from syren.dataset.state import locked
with locked(Path(sys.argv[1])):
    print("held", flush=True)
    time.sleep(60)
"""
ADD = """
import sys
from pathlib import Path
from syren.dataset.dataset import add_render, default_layout
for _ in range(8):
    add_render(Path(sys.argv[1]), Path(sys.argv[2]), default_layout)
"""


@pytest.fixture
def plain(tmp_path: Path) -> Path:
    folder = tmp_path / "out" / "shop"
    folder.mkdir(parents=True)
    Image.new("RGB", (2, 1)).save(folder / "0001.png")
    (folder / "0001.json").write_text(json.dumps({"image": "0001.png", "camera": {}}))
    return folder / "0001.json"


def start(code: str, *arguments: Path) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-c", code, *map(str, arguments)], stdout=subprocess.PIPE, text=True
    )


def line_of(stream: IO[str] | None) -> str:
    assert stream is not None
    return stream.readline().strip()


@pytest.fixture
def holder(plain: Path) -> Iterator[subprocess.Popen[str]]:
    with start(HOLD, plain.with_name("chairs")) as process:
        assert line_of(process.stdout) == "held"
        yield process
        process.kill()


def test_several_processes_can_add_to_one_dataset(plain: Path) -> None:
    target = plain.with_name("chairs")
    workers = [start(ADD, plain, target) for _ in range(3)]
    assert [worker.wait(60) for worker in workers] == [0, 0, 0]
    for worker in workers:
        worker.communicate()
    rows = [json.loads(line) for line in (target / "metadata.jsonl").read_text().splitlines()]
    names = {f"images/shop_chairs_img_{number}.png" for number in range(1, 25)}
    assert len(rows) == 24
    assert {row["file_name"] for row in rows} == names
    assert list(plain.parent.glob("*.lock")) == []


def test_a_dataset_in_use_by_another_process_is_named_in_the_error(
    plain: Path, holder: subprocess.Popen[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(state, "LOCK_WAIT_S", 0.1)
    target = plain.with_name("chairs")
    with pytest.raises(ValueError, match="chairs is in use"):
        add_render(plain, target, default_layout)
    assert not target.exists()


def test_a_process_that_was_killed_leaves_no_lock_behind(
    plain: Path, holder: subprocess.Popen[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    holder.kill()
    holder.wait()
    monkeypatch.setattr(state, "LOCK_WAIT_S", 5)
    assert add_render(plain, plain.with_name("chairs"), default_layout).number == 1
    assert list(plain.parent.glob("*.lock")) == []


def test_the_dataset_is_locked_until_its_shared_files_are_written(
    plain: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(state, "LOCK_WAIT_S", 0.1)
    target = plain.with_name("chairs")
    seen: list[str] = []

    def try_to_read() -> None:
        with pytest.raises(ValueError, match="in use"):
            load_state(target)
        seen.append("locked")

    rules = Rules(finish=try_to_read)
    add_render(plain, target, lambda _render, _out: try_to_read(), rules)
    assert seen == ["locked", "locked"]
    assert load_state(target) is not None


def test_an_export_locks_its_dataset(plain: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(state, "LOCK_WAIT_S", 0.1)

    def try_to_read() -> None:
        with pytest.raises(ValueError, match="in use"):
            load_state(plain.with_name("tables"))

    assert export(plain.parent, "tables", default_layout, Rules(finish=try_to_read))[1] == 1
