import json
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from filelock import FileLock, Timeout
from pydantic import BaseModel

MAX_LABELS = 255
LOCK_WAIT_S = 60


class StoredLayout(BaseModel):
    name: str
    layout: dict[str, Any]


class State(BaseModel):
    next_number: int = 1
    labels: dict[str, int] = {}
    layout: StoredLayout | None = None
    splits: dict[str, int] = {}


def _default_name(project: str, dataset: str, number: int, _split: str | None) -> str:
    prefix = dataset if f"{dataset}_".startswith(f"{project}_") else f"{project}_{dataset}"
    return f"{prefix}_img_{number}"


@dataclass(frozen=True)
class Rules:
    name: Callable[[str, str, int, str | None], str] = _default_name
    splits: Mapping[str, float] = field(default_factory=dict[str, float])
    needs: frozenset[str] = frozenset()
    layout: StoredLayout | None = None
    finish: Callable[[], None] = lambda: None


@contextmanager
def locked(target: Path) -> Generator[None]:
    path = target.with_name(f".{target.name}.lock")
    lock = FileLock(path)
    try:
        lock.acquire(timeout=LOCK_WAIT_S)
    except Timeout as exc:
        raise ValueError(
            f"the dataset {target.name} is in use by another syren process; try again later"
        ) from exc
    try:
        yield
    finally:
        # only safe while the lock is held; on windows filelock deletes it after the release
        with suppress(PermissionError):
            path.unlink(missing_ok=True)
        lock.release()


def state_path(target: Path) -> Path:
    return target.with_name(f"{target.name}.state.json")


def load_state(target: Path) -> State | None:
    if not target.is_dir():
        return None
    with locked(target):
        return _read_state(target)


def _read_state(target: Path) -> State | None:
    path = state_path(target)
    if target.is_dir() and path.is_file():
        return State.model_validate_json(path.read_bytes())
    return None


def check_split(rules: Rules, split: str | None) -> None:
    if split is not None and split not in rules.splits:
        raise ValueError(f"unknown split {split!r}; {', '.join(rules.splits) or 'no splits here'}")


def choose_split(target: Path, rules: Rules, images: int = 1) -> str | None:
    state = load_state(target) or State()
    return _next_split(rules, state.splits, images)


def _next_split(rules: Rules, counts: Mapping[str, int], images: int = 1) -> str | None:
    if not rules.splits:
        return None
    total = sum(counts.values()) + images
    return max(rules.splits, key=lambda name: rules.splits[name] * total - counts.get(name, 0))


def register_next_image(
    target: Path, labels: dict[str, int], rules: Rules, chosen: str | None
) -> tuple[State, str | None]:
    state = _read_state(target) or State(layout=rules.layout)
    if state.layout != rules.layout:
        raise ValueError(f"the dataset {target.name} was started with another layout")
    check_split(rules, chosen)
    split = chosen or _next_split(rules, state.splits)
    if split is not None:
        state.splits[split] = state.splits.get(split, 0) + 1
    for label in labels:
        state.labels.setdefault(label, len(state.labels) + 1)
    if len(state.labels) > MAX_LABELS:
        raise ValueError(f"a dataset holds at most {MAX_LABELS} labels")
    state.next_number += 1
    target.mkdir(parents=True, exist_ok=True)
    write_json(state_path(target), state.model_dump())
    return state, split


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
