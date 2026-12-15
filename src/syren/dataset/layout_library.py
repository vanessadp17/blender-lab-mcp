import json
from pathlib import Path
from typing import Any

from syren.config import Settings
from syren.dataset.dataset import (
    Layout,
    load_layout_script,
    renders_for,
    try_layout,
)
from syren.dataset.layout_writer import compile_layout
from syren.dataset.layouts import BUILTIN_DIR, custom_dir, load, resolve
from syren.dataset.state import Rules, load_state
from syren.profiles import PLAIN_NAME, find_files


def new_layout(settings: Settings, name: str | None = None) -> tuple[Layout, Rules]:
    if name is None and settings.layout is not None and settings.layout_script is not None:
        raise ValueError(
            "the settings layout and layout_script are both set; "
            "clear one with syren config unset, or name a layout"
        )
    name = name or settings.layout
    if name is None:
        return load_layout_script(settings.layout_script), Rules()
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
        return load_layout_script(settings.layout_script), Rules()
    return compile_layout(stored.name, stored.layout)


def list_layouts() -> list[dict[str, Any]]:
    files = find_files(BUILTIN_DIR, custom_dir())
    return [
        {"name": name, "custom": custom, **_summary(name)}
        for name, (_, custom) in sorted(files.items())
    ]


def _summary(name: str) -> dict[str, Any]:
    try:
        layout = load(name)
        rules = compile_layout(name, layout)[1]
    except (ValueError, OSError) as exc:
        return {"problem": str(exc)}
    return {
        "description": layout.get("description", ""),
        "splits": dict(rules.splits),
        "renders": renders_for(rules.needs),
    }


def preview(layout: str | dict[str, Any]) -> dict[str, Any]:
    if isinstance(layout, str):
        return _preview(layout, load(layout))
    return _preview("draft", resolve(layout))


def _preview(name: str, resolved: dict[str, Any]) -> dict[str, Any]:
    save, rules = compile_layout(name, resolved)
    trial = try_layout(save, rules)
    return {
        "layout": resolved,
        "renders": renders_for(rules.needs),
        "files": trial.files,
        "contents": trial.contents,
    }


def save_layout(name: str, layout: dict[str, Any], replace: bool = False) -> Path:
    if not PLAIN_NAME.fullmatch(name):
        raise ValueError(f"layout name {name!r} must be lowercase letters, digits and underscores")
    path = custom_dir() / f"{name}.json"
    if (BUILTIN_DIR / path.name).exists() and not path.exists():
        raise ValueError(f"{name!r} is a built in layout, pick another name")
    if path.exists() and not replace:
        raise ValueError(f"the layout {name} already exists; pass replace to overwrite it")
    _preview(name, resolve(layout, (name,)))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(layout, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
