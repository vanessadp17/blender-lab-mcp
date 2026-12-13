import hashlib
from importlib.metadata import metadata
from pathlib import Path

import syren

LICENSE = Path(__file__).parents[2] / "LICENSE"
ADD_ON = Path(syren.__file__).parent / "vendor" / "blender-lab-mcp"


def test_the_package_metadata_names_the_licence_in_the_repository() -> None:
    package = metadata("syren")
    assert package["License-Expression"] == "GPL-3.0-or-later"
    assert package.get_all("License-File") == ["LICENSE"]
    assert "GNU GENERAL PUBLIC LICENSE\n                       Version 3" in LICENSE.read_text()


def test_the_package_has_the_unmodified_blender_add_on_and_its_notice() -> None:
    checksum, name = (ADD_ON / "SHA256SUMS").read_text().split()
    assert hashlib.sha256((ADD_ON / name).read_bytes()).hexdigest() == checksum
    assert "GPL-3.0-or-later" in (ADD_ON / "README.md").read_text()
