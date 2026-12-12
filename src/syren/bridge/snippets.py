import importlib.util
from pathlib import Path


def build_call(module: str, function: str, **kwargs: object) -> str:
    spec = importlib.util.find_spec(module)
    if spec is None or spec.origin is None:
        raise ModuleNotFoundError(module)
    source = Path(spec.origin).read_text()
    return f"{source}\nresult = {function}(**{kwargs!r})\n"
