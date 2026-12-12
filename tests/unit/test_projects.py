import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from blender_lab.projects import load_manifest, record_save


@pytest.fixture
def shop(tmp_path: Path) -> Path:
    path = tmp_path / "shop" / "shop.blend"
    path.parent.mkdir()
    return path


def test_the_first_save_writes_a_manifest_beside_the_scene(shop: Path) -> None:
    before = datetime.now(UTC)
    manifest = record_save(shop, "5.3.0", "iphone_15_pro")
    assert manifest is not None
    assert before <= manifest.created <= datetime.now(UTC)
    stored = json.loads((shop.parent / "manifest.json").read_text(encoding="utf-8"))
    assert stored.pop("created")
    assert stored == {
        "version": 1,
        "name": "shop",
        "units": "mm",
        "blender_version": "5.3.0",
        "default_profile": "iphone_15_pro",
    }
    assert load_manifest(shop) == manifest
    assert [p.name for p in shop.parent.iterdir()] == ["manifest.json"]


def test_a_later_save_updates_the_version_and_keeps_the_rest(shop: Path) -> None:
    first = record_save(shop, "5.3.0", "iphone_15_pro")
    path = shop.parent / "manifest.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "seed": 7}))
    later = record_save(shop, "5.3.1")
    assert first is not None
    assert later is not None
    assert later.created == first.created
    assert (later.blender_version, later.default_profile) == ("5.3.1", "iphone_15_pro")
    assert json.loads(path.read_text())["seed"] == 7


def test_a_later_save_can_change_the_default_profile(shop: Path) -> None:
    record_save(shop, "5.3.0", "iphone_15_pro")
    changed = record_save(shop, "5.3.0", "iphone_13")
    assert changed is not None
    assert changed.default_profile == "iphone_13"


def test_a_copy_takes_the_default_profile_but_is_a_new_project(shop: Path, tmp_path: Path) -> None:
    record_save(shop, "5.3.0", "iphone_15_pro")
    copy = tmp_path / "copy" / "copy.blend"
    copy.parent.mkdir()
    manifest = record_save(copy, "5.3.0", copied_from=shop)
    assert manifest is not None
    assert (manifest.name, manifest.default_profile) == ("copy", "iphone_15_pro")


def test_a_project_without_a_manifest_has_none(shop: Path) -> None:
    assert load_manifest(shop) is None


def test_a_loose_file_gets_no_manifest(tmp_path: Path) -> None:
    assert record_save(tmp_path / "office.blend", "5.3.0") is None
    (tmp_path / "manifest.json").write_text("{}")
    assert load_manifest(tmp_path / "office.blend") is None


@pytest.mark.parametrize("text", ["{broken", "[]", '{"version": 2, "name": "shop"}'])
def test_a_manifest_that_cannot_be_read_is_never_replaced(shop: Path, text: str) -> None:
    path = shop.parent / "manifest.json"
    path.write_text(text)
    with pytest.raises(ValueError, match=r"manifest\.json"):
        record_save(shop, "5.3.0")
    assert path.read_text() == text
