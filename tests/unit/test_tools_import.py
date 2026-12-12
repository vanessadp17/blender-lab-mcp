import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.mcp_helpers import call, server_for
from tests.model_files import BOX_MM, write_box_glb, write_box_gltf, write_box_obj
from tests.unit.fake_blender import FakeBlender, ok


def models(tmp_path: Path) -> Path:
    return tmp_path / "assets" / "models"


def imported(size: list[float] | tuple[float, ...] = BOX_MM) -> dict[str, object]:
    return {
        "name": "box",
        "label": None,
        "dimensions_mm": list(size),
        "location_mm": [0.0, 0.0, 0.0],
        "scale_factor": 0.001,
        "parts": [{"name": "box", "dimensions_mm": list(size)}],
    }


def test_import_model_sends_the_resolved_path_and_the_unit(tmp_path: Path) -> None:
    path = write_box_obj(models(tmp_path), "mm")
    with FakeBlender(ok(imported())) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "import_model",
            name="box",
            path="box_mm.obj",
            file_unit="mm",
            location_mm=[100, 0, 0],
            label="box",
        )
    assert not failed
    assert data["file_unit"] == "mm"
    code = fake.requests[0]["code"]
    assert "def import_model" in code
    assert f"'path': {str(path.resolve())!r}" in code
    assert "'file_format': 'obj'" in code
    assert "'unit_m': 0.001" in code
    assert "'location_mm': (100.0, 0.0, 0.0)" in code
    assert "'label': 'box'" in code


@pytest.mark.parametrize(("unit", "unit_m"), [("cm", 0.01), ("m", 1.0)])
def test_import_model_sends_each_obj_unit_in_metres(
    unit: str, unit_m: float, tmp_path: Path
) -> None:
    write_box_obj(models(tmp_path), unit)
    with FakeBlender(ok(imported())) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "import_model",
            name="box",
            path=f"box_{unit}.obj",
            file_unit=unit,
        )
    assert not failed
    assert f"'unit_m': {unit_m!r}" in fake.requests[0]["code"]


@pytest.mark.parametrize(("writer", "file_unit"), [(write_box_gltf, None), (write_box_glb, "m")])
def test_import_model_reads_gltf_in_metres(
    writer: Callable[[Path], Path], file_unit: str | None, tmp_path: Path
) -> None:
    path = writer(models(tmp_path) / "sub")
    arguments = {"file_unit": file_unit} if file_unit else {}
    with FakeBlender(ok(imported())) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "import_model",
            name="box",
            path=f"sub/{path.name}",
            **arguments,
        )
    assert not failed
    assert data["file_unit"] == "m"
    assert "'file_format': 'gltf'" in fake.requests[0]["code"]
    assert "'unit_m': 1.0" in fake.requests[0]["code"]


def test_an_obj_without_a_unit_is_refused(tmp_path: Path) -> None:
    write_box_obj(models(tmp_path), "mm")
    with FakeBlender(ok(imported())) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path), "import_model", name="box", path="box_mm.obj"
        )
    assert failed
    assert fake.requests == []


@pytest.mark.parametrize("unit", ["mm", "cm"])
def test_a_gltf_in_another_unit_is_refused(unit: str, tmp_path: Path) -> None:
    write_box_gltf(models(tmp_path))
    with FakeBlender(ok(imported())) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "import_model",
            name="box",
            path="box.gltf",
            file_unit=unit,
        )
    assert failed
    assert fake.requests == []


def link_folder(link: Path, target: Path) -> None:
    if sys.platform == "win32":
        # a junction needs no special rights, a symbolic link does
        command = ["cmd", "/c", "mklink", "/J", str(link), str(target)]
        subprocess.run(command, check=True, capture_output=True)
    else:
        link.symlink_to(target)


def test_paths_outside_the_models_folder_are_refused(tmp_path: Path) -> None:
    write_box_obj(models(tmp_path), "mm")
    outside = write_box_obj(tmp_path / "elsewhere", "mm")
    link_folder(models(tmp_path) / "link", outside.parent)
    assert (models(tmp_path) / "link" / outside.name).is_file()
    (models(tmp_path) / "model.fbx").write_text("")
    (models(tmp_path) / "folder.obj").mkdir()
    for path in [
        "../elsewhere/box_mm.obj",
        str(outside),
        "link/box_mm.obj",
        "missing.obj",
        "model.fbx",
        "folder.obj",
        "",
    ]:
        with FakeBlender(ok(imported())) as fake:
            failed, _ = call(
                server_for(fake.port, tmp_path),
                "import_model",
                name="box",
                path=path,
                file_unit="mm",
            )
        assert failed, path
        assert fake.requests == [], path


@pytest.mark.parametrize(
    ("reported", "fails"),
    [
        (BOX_MM, False),
        ((100.9, 198.1, 302.9), False),
        ((101.1, 200.0, 300.0), True),
        ((100000.0, 200000.0, 300000.0), True),
    ],
)
def test_expected_size_allows_one_percent(
    reported: tuple[float, ...], fails: bool, tmp_path: Path
) -> None:
    write_box_obj(models(tmp_path), "mm")
    with FakeBlender(ok(imported(reported))) as fake:
        failed, _ = call(
            server_for(fake.port, tmp_path),
            "import_model",
            name="box",
            path="box_mm.obj",
            file_unit="mm",
            expected_size_mm=list(BOX_MM),
        )
    assert failed is fails


def test_without_an_expected_size_any_readback_is_returned(tmp_path: Path) -> None:
    write_box_obj(models(tmp_path), "mm")
    with FakeBlender(ok(imported((1e5, 2e5, 3e5)))) as fake:
        failed, data = call(
            server_for(fake.port, tmp_path),
            "import_model",
            name="box",
            path="box_mm.obj",
            file_unit="m",
        )
    assert not failed
    assert data["dimensions_mm"] == [1e5, 2e5, 3e5]


def test_instructions_describe_import_model(tmp_path: Path) -> None:
    instructions = server_for(1, tmp_path).instructions or ""
    assert "import_model" in instructions
    assert "assets/models" in instructions
