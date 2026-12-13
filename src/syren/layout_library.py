from pathlib import Path

from syren.config import Settings
from syren.dataset import Layout, Rules, load_layout, load_state
from syren.layout_writer import compile_layout
from syren.layouts import load


def new_layout(settings: Settings, name: str | None = None) -> tuple[Layout, Rules]:
    if name is None and settings.layout is not None and settings.layout_script is not None:
        raise ValueError(
            "the settings layout and layout_script are both set; "
            "clear one with syren config unset, or name a layout"
        )
    name = name or settings.layout
    if name is None:
        return load_layout(settings.layout_script), Rules()
    return compile_layout(name, load(name))


def layout_for(target: Path, name: str | None, settings: Settings) -> tuple[Layout, Rules]:
    state = load_state(target)
    if state is None:
        return new_layout(settings, name)
    stored = state.layout
    if name is not None and (stored is None or stored.name != name):
        used = (
            "was started without a layout file"
            if stored is None
            else f"uses the layout {stored.name}"
        )
        raise ValueError(f"the dataset {target.name} {used}, so it cannot use {name}")
    if stored is None:
        return load_layout(settings.layout_script), Rules()
    return compile_layout(stored.name, stored.layout)
