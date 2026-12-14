from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from syren import profiles
from syren.tools import Mm, Px

INSTRUCTIONS = """\
Device profiles give a camera the real lens of a phone. list_profiles shows them, and
create_camera(optics={"profile": "iphone_15_pro", "lens": "tele"}, ...) takes the focal length,
sensor, resolution and aperture from it; f_number sets another aperture. A lens can have modes,
such as 48mp, and "mode": "48mp" beside the lens uses one. The aperture sets the depth of field,
focused on the target. profile_from_photo builds your own profile from the EXIF of a jpeg from your
phone, and save_profile stores one from typed values."""


def register(server: FastMCP, profiles_dir: Path) -> None:
    @server.tool()
    def list_profiles() -> dict[str, Any]:
        """List the device profiles, built in and custom, with the lenses and modes of each.

        A file that cannot be read is under broken, with what is wrong in it.
        """
        return profiles.list_profiles(profiles_dir)

    @server.tool()
    def profile_from_photo(
        path: str,
        profile: str,
        lens: str = "main",
        name: str | None = None,
        source: str | None = None,
    ) -> dict[str, Any]:
        """Save a custom profile lens from the EXIF of a jpeg taken with the real device.

        The photo needs FocalLength, FocalLengthIn35mmFilm and FNumber, which phone cameras write.
        The sensor width is derived from them. The profile is created, or the lens added to it
        when it already exists as a custom profile. Use the ordinary photo, not an HDR export.
        """
        values = profiles.lens_from_exif(Path(path), source)
        saved = profiles.save_profile(profiles_dir, profile, lens, values, name=name)
        return _saved(profile, lens, values, saved)

    @server.tool()
    def save_profile(
        profile: str,
        lens: str,
        focal_length_mm: Mm,
        resolution_px: tuple[Px, Px],
        f_number: Mm,
        sensor_width_mm: Mm | None = None,
        equivalent_focal_mm: Mm | None = None,
        name: str | None = None,
    ) -> dict[str, Any]:
        """Save a custom profile lens from typed values, in millimetres.

        resolution_px is (width, height). Give the size of the sensor as sensor_width_mm or as the
        35mm equivalent focal length, equivalent_focal_mm, and not both. The result has both, to
        compare with the spec sheet. A built in profile name cannot be reused.
        """
        values = profiles.Lens(
            focal_length_mm=focal_length_mm,
            equivalent_focal_mm=equivalent_focal_mm,
            sensor_width_mm=sensor_width_mm,
            resolution_px=resolution_px,
            f_number=f_number,
            source="typed by hand",
        )
        saved = profiles.save_profile(profiles_dir, profile, lens, values, name=name)
        return _saved(profile, lens, values, saved)


def _saved(profile: str, lens: str, values: profiles.Lens, path: Path) -> dict[str, Any]:
    return {
        "profile": profile,
        "lens_name": lens,
        "values": values.model_dump(exclude_none=True),
        "sensor": values.sensor_sizes(),
        "path": str(path),
    }
