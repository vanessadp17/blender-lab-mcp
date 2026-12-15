import subprocess
import sys
from pathlib import Path

import syren.dataset
from syren.dataset.dataset import load_layout_script, try_layout


def test_the_dataset_package_exports_only_what_layout_scripts_use() -> None:
    assert sorted(syren.dataset.__all__) == ["Render", "default_layout"]


def test_the_dataset_package_does_not_need_mcp() -> None:
    code = "import sys, syren.dataset; print([m for m in sys.modules if m.split('.')[0] == 'mcp'])"
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert run.stdout.strip() == "[]"


def test_a_layout_script_can_build_on_the_default_layout(tmp_path: Path) -> None:
    script = tmp_path / "my_layout.py"
    script.write_text(
        "from syren.dataset import Render, default_layout\n"
        "def save(render: Render, out):\n"
        "    default_layout(render, out)\n"
    )
    report = try_layout(load_layout_script(script))
    assert report.unsaved == []
    assert "metadata.jsonl" in report.files
