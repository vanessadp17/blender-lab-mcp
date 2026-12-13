import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from syren.bridge.client import BlenderClient
from syren.dataset import default_layout
from syren.formats import ImageFormat
from syren.rendering import MASKS, RenderOptions, add_image, render_image
from tests.unit.fake_blender import FakeBlender, arguments, renders_a_chair


def render(tmp_path: Path, **options: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    with FakeBlender(renders_a_chair) as fake:
        client = BlenderClient("127.0.0.1", fake.port, 1.0)
        info = render_image(client, tmp_path, RenderOptions(**options), timeout=5)
    return info, arguments(fake.requests[0])


def test_an_image_can_be_rendered_and_added_in_two_steps(tmp_path: Path) -> None:
    info, _ = render(tmp_path / "staging")
    added = add_image(Path(info["metadata_path"]), tmp_path / "shop" / "chairs", default_layout)
    assert added == {
        "project": "shop",
        "dataset": "chairs",
        "dataset_path": str(tmp_path / "shop" / "chairs"),
        "number": 1,
        "name": "shop_chairs_img_1",
        "labels": ["chair"],
    }
    assert (tmp_path / "shop" / "chairs" / "masks" / "shop_chairs_img_1.png").is_file()


@pytest.mark.parametrize(
    ("needs", "asked", "kept"),
    [
        (frozenset[str](), (False, False, False, False), (False, False)),
        (MASKS, (True, False, False, False), (True, True)),
        (frozenset({"object_mask"}), (True, False, False, False), (False, True)),
        (frozenset({"objects"}), (True, False, False, False), (False, True)),
        (frozenset({"objects", "box"}), (True, False, False, False), (False, False)),
        (frozenset({"full_box"}), (False, False, False, True), (False, False)),
        (frozenset({"depth", "normals"}), (False, True, True, False), (False, False)),
    ],
)
def test_blender_is_asked_only_for_what_is_needed(
    tmp_path: Path,
    needs: frozenset[str],
    asked: tuple[bool, bool, bool, bool],
    kept: tuple[bool, bool],
) -> None:
    info, sent = render(tmp_path, needs=needs)
    assert (sent["object_mask"], sent["depth"], sent["normals"], sent["boxes"]) == asked
    assert (info["mask_path"] is not None, info["object_mask_path"] is not None) == kept


def test_the_format_and_its_quality_go_to_blender(tmp_path: Path) -> None:
    _, sent = render(tmp_path, format=ImageFormat.JPEG, quality=80, camera_name="phone")
    assert (sent["file_format"], sent["settings"]) == ("JPEG", {"quality": 80})
    assert sent["camera_name"] == "phone"


def test_options_that_do_not_fit_fail_before_blender_is_called(tmp_path: Path) -> None:
    client = BlenderClient("127.0.0.1", 1, 1.0)
    with pytest.raises(ValueError, match="png does not take quality"):
        render_image(client, tmp_path, RenderOptions(quality=80), timeout=5)


def test_the_shared_code_does_not_need_mcp() -> None:
    code = (
        "import sys, syren.rendering; print([m for m in sys.modules if m.split('.')[0] == 'mcp'])"
    )
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert run.stdout.strip() == "[]"
