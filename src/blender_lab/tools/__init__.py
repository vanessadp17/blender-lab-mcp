import math
from collections.abc import Sequence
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
