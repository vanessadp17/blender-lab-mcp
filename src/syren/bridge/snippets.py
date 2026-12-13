import importlib.util
from pathlib import Path

from syren import __version__

PROJECT = "syren.blender_side.project"


def build_call(module: str, function: str, **kwargs: object) -> str:
    return f"{_source(module)}\nresult = {function}(**{kwargs!r})\n"


def build_change(module: str, function: str, **kwargs: object) -> str:
    return with_mark(build_call(module, function, **kwargs))


def with_mark(code: str) -> str:
    # the mark runs last, so code that fails leaves the scene without one
    return f"{code}\n\n{_source(PROJECT)}\nmark_scene({__version__!r})\n"


def _source(module: str) -> str:
    spec = importlib.util.find_spec(module)
    if spec is None or spec.origin is None:
        raise ModuleNotFoundError(module)
    return Path(spec.origin).read_text()
