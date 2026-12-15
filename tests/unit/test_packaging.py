import hashlib
import tomllib
from importlib.metadata import metadata
from pathlib import Path
from zipfile import ZipFile

import syren
from syren import profiles
from syren.dataset import layouts
from syren.setup import ADD_ON_DIR, ADD_ON_VERSION

LICENSE = Path(__file__).parents[2] / "LICENSE"
PACKAGE = Path(syren.__file__).parent
SHIPPED = (profiles.BUILTIN_DIR, layouts.BUILTIN_DIR)


def test_the_package_metadata_names_the_licence_in_the_repository() -> None:
    package = metadata("syren")
    assert package["License-Expression"] == "GPL-3.0-or-later"
    assert package.get_all("License-File") == ["LICENSE"]
    assert "GNU GENERAL PUBLIC LICENSE\n                       Version 3" in LICENSE.read_text()


def test_the_package_has_the_unmodified_blender_add_on_and_its_notice() -> None:
    checksum, name = (ADD_ON_DIR / "SHA256SUMS").read_text().split()
    assert hashlib.sha256((ADD_ON_DIR / name).read_bytes()).hexdigest() == checksum
    assert "GPL-3.0-or-later" in (ADD_ON_DIR / "README.md").read_text()
    with ZipFile(ADD_ON_DIR / name) as archive:
        manifest = tomllib.loads(archive.read("blender_manifest.toml").decode())
    assert manifest["version"] == ADD_ON_VERSION


def test_files_we_ship_as_data_are_in_one_folder() -> None:
    builtin = PACKAGE / "builtin"
    assert (builtin / "camera_profiles", builtin / "dataset_layouts") == SHIPPED
    assert not (PACKAGE / "assets").exists()
    assert not (PACKAGE / "dataset_layouts").exists()
