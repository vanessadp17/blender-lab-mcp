from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from blender_lab import profiles
from blender_lab.tools import Mm, Px

INSTRUCTIONS = """\
Device profiles give a camera the real lens of a phone. list_profiles shows them, and
create_camera(profile="iphone_15_pro", lens="tele") takes the focal length, sensor, resolution and
aperture from it; explicit arguments override the profile. The aperture sets the depth of field,
focused on the target. profile_from_photo builds your own profile from the EXIF of a jpeg from your
phone, and save_profile stores one from typed values."""


def register(server: FastMCP, profiles_dir: Path) -> None:
    @server.tool()
    def list_profiles() -> dict[str, Any]:
        """List the device profiles, built in and custom, with the lenses each one has."""
        return {"profiles": profiles.list_profiles(profiles_dir)}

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
        return {
            "profile": profile,
            "lens_name": lens,
            "values": values.model_dump(),
            "path": str(saved),
        }

    @server.tool()
    def save_profile(
        profile: str,
        lens: str,
        focal_length_mm: Mm,
        sensor_width_mm: Mm,
        resolution_px: tuple[Px, Px],
        f_number: Mm,
        name: str | None = None,
    ) -> dict[str, Any]:
        """Save a custom profile lens from typed values, in millimetres.

        resolution_px is (width, height). The 35mm equivalent focal length is worked out from the
        sensor. A built in profile name cannot be reused.
        """
        resolution = (resolution_px[0], resolution_px[1])
        values = profiles.Lens(
            focal_length_mm=focal_length_mm,
            equivalent_focal_mm=profiles.equivalent_focal_mm(
                focal_length_mm, sensor_width_mm, resolution
            ),
            sensor_width_mm=sensor_width_mm,
            resolution_px=resolution,
            f_number=f_number,
            sensor_width_from="typed",
            source="typed by hand",
        )
        saved = profiles.save_profile(profiles_dir, profile, lens, values, name=name)
        return {
            "profile": profile,
            "lens_name": lens,
            "values": values.model_dump(),
            "path": str(saved),
        }
