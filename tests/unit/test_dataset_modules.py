import ast
from graphlib import TopologicalSorter
from pathlib import Path

import syren.dataset

PACKAGE = Path(syren.dataset.__file__).parent


def imports_in_the_package(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    return {name.split(".")[2] for name in found if name and name.startswith("syren.dataset.")}


def test_the_dataset_modules_do_not_import_each_other_in_a_circle() -> None:
    graph = {path.stem: imports_in_the_package(path) for path in PACKAGE.glob("[!_]*.py")}
    assert {"dataset", "state", "index", "samples"} <= graph.keys()
    assert list(TopologicalSorter(graph).static_order())
