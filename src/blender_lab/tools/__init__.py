import math
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Annotated

from pydantic import Field

Mm = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Pct = Annotated[float, Field(gt=-100, lt=100, allow_inf_nan=False)]
Px = Annotated[int, Field(gt=0)]


def check_close(
    actual: Sequence[float],
    expected: Sequence[float],
    message: str,
    rel_tol: float = 1e-4,
    abs_tol: float = 1e-3,
) -> None:
    if not all(
        math.isclose(a, r, rel_tol=rel_tol, abs_tol=abs_tol)
        for a, r in zip(actual, expected, strict=True)
    ):
        raise ValueError(message)


def asset_file(folder: Path, path: str, suffixes: Collection[str]) -> Path:
    if Path(path).is_absolute():
        raise ValueError(f"give the path relative to {folder}, not {path!r}")
    resolved = (folder / path).resolve()
    if not resolved.is_relative_to(folder.resolve()):
        raise ValueError(f"{path!r} is outside {folder}")
    if resolved.suffix.lower() not in suffixes:
        raise ValueError(f"{path!r} is not one of {', '.join(suffixes)}")
    if not resolved.is_file():
        raise ValueError(f"there is no file {path!r} in {folder}")
    return resolved
