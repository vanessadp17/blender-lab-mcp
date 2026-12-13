from pathlib import Path

import pytest

from syren import setup
from syren.config import Settings


@pytest.mark.usefixtures("blender_client")
def test_the_add_on_installs_into_an_empty_blender_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BLENDER_USER_RESOURCES", str(tmp_path / "profile"))
    blender = setup.find_blender(Settings().blender_bin)
    assert setup.blender_version(blender).startswith("5.3")
    assert setup.read_state(blender).version is None
    assert setup.install_add_on(blender).ready
    assert setup.install_add_on(blender).ready
