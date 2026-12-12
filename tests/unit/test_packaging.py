from importlib.metadata import metadata
from pathlib import Path

LICENSE = Path(__file__).parents[2] / "LICENSE"


def test_the_package_metadata_names_the_licence_in_the_repository() -> None:
    package = metadata("syren")
    assert package["License-Expression"] == "GPL-3.0-or-later"
    assert package.get_all("License-File") == ["LICENSE"]
    assert "GNU GENERAL PUBLIC LICENSE\n                       Version 3" in LICENSE.read_text()
