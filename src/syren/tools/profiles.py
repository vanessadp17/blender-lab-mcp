from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from syren import profiles
from syren.profiles import Positive
from syren.tools import Mm, Px

INSTRUCTIONS = """\
Device profiles give a camera the real lens of a phone or camera. list_profiles shows them, and
create_camera(optics={"profile": "iphone_15_pro", "lens": "tele"}, ...) takes the focal length,
sensor, resolution and aperture from it; f_number sets another aperture. A lens can have modes,
such as 48mp, and "mode": "48mp" beside the lens uses one. A lens with a range zooms, as on a
camera, with "focal_length_mm": 50 beside the lens. A phone that lists a zoom takes
optics={"profile": "my_phone", "zoom": 7} and picks the lens as the phone does. The aperture sets
the depth of field, focused on the target. profile_from_photo builds your own profile from the EXIF
of a jpeg from your phone, and save_profile stores one from typed values. save_mode adds a mode to a
lens of your own profile. A built in profile cannot be changed, so copy_profile makes one of your
own from it."""

TYPED_BY_HAND = "typed by hand"


def register(server: FastMCP, profiles_dir: Path) -> None:
    @server.tool()
    def list_profiles() -> dict[str, Any]:
        """List the device profiles, built in and custom, with the lenses and modes of each.

        A lens that zooms has a range, with its focal lengths and the widest f-number at each. zoom
        is null when a phone has no zoom values. Otherwise it has the highest zoom and the steps,
        each the zoom from which the phone uses that lens or mode. A file that cannot be read is
        under broken, with what is wrong in it.
        """
        return profiles.list_profiles(profiles_dir)

    @server.tool()
    def profile_from_photo(
        path: str,
        profile: str,
        lens: str = "main",
        mode: str | None = None,
        name: str | None = None,
        source: str | None = None,
    ) -> dict[str, Any]:
        """Save a custom profile lens, or a mode of one, from a jpeg taken with the real device.

        The photo needs FocalLength, FocalLengthIn35mmFilm and FNumber, which phone cameras write.
        The sensor width is derived from them. The profile is created, or the lens added to it
        when it already exists as a custom profile. Use the ordinary photo, not an HDR export. A
        photo taken with digital zoom is refused, and one in an unusual shape gets a warning.

        With mode, such as 48mp or 2x, the photo is compared with the saved lens and only what
        differs is saved. Save the lens from an ordinary photo first.
        """
        if mode is not None:
            if name is not None:
                raise ValueError("a mode does not name the profile, so leave out name")
            default = profiles.load_lens(profiles_dir, profile, lens)
            found = profiles.mode_from_exif(Path(path), lens, default, source)
            saved = profiles.save_mode(profiles_dir, profile, lens, mode, found)
            return _saved(profiles_dir, saved, lens, mode)
        values = profiles.lens_from_exif(Path(path), source)
        profiles.refuse_zoomed(profiles_dir, profile, values)
        saved = profiles.save_profile(profiles_dir, profile, lens, values, name=name)
        warning = profiles.shape_warning(values.resolution_px)
        return _saved(profiles_dir, saved, lens) | ({"warning": warning} if warning else {})

    @server.tool()
    def save_profile(
        profile: str,
        lens: str,
        resolution_px: tuple[Px, Px] | None = None,
        focal_length_mm: Mm | None = None,
        f_number: Mm | None = None,
        range: list[profiles.LensPoint] | None = None,
        sensor_width_mm: Mm | None = None,
        equivalent_focal_mm: Mm | None = None,
        name: str | None = None,
        zoom_from: Positive | None = None,
        max_zoom: Positive | None = None,
    ) -> dict[str, Any]:
        """Save a custom profile lens from typed values, in millimetres.

        resolution_px is (width, height). Give the size of the sensor as sensor_width_mm or as the
        35mm equivalent focal length, equivalent_focal_mm, and not both. The result has both, to
        compare with the spec sheet.

        A zoom lens takes range in place of focal_length_mm and f_number: its focal lengths with the
        widest f-number at each, from the wide end to the long end, such as
        [{"focal_length_mm": 24, "f_number": 2.8}, {"focal_length_mm": 70, "f_number": 4}]. Two
        points with the same f-number mean that it is the same between them. It needs
        sensor_width_mm, and the equivalent in the result is that of the wide end.

        zoom_from is the zoom at which a phone changes to this lens, such as 0.5, 1 or 5, and
        max_zoom the highest zoom of the phone, which it needs as soon as one lens has a zoom_from.
        Never guess them. A lens with a range takes no zoom_from.

        A lens that is already there is replaced and keeps its modes, and its zoom_from unless you
        give another. With zoom_from or max_zoom and no values of the lens, only those change and
        the lens keeps its values and its source. A built in profile cannot be changed; copy it with
        copy_profile first.
        """
        typed = {
            "focal_length_mm": focal_length_mm,
            "equivalent_focal_mm": equivalent_focal_mm,
            "sensor_width_mm": sensor_width_mm,
            "range": range,
            "resolution_px": resolution_px,
            "f_number": f_number,
        }
        if any(typed.values()):
            values = profiles.Lens.model_validate(
                {**typed, "zoom_from": zoom_from, "source": TYPED_BY_HAND}
            )
        else:
            values = _same_lens(profiles_dir, (profile, lens), zoom_from, max_zoom)
        saved = profiles.save_profile(
            profiles_dir, profile, lens, values, name=name, max_zoom=max_zoom
        )
        return _saved(profiles_dir, saved, lens)

    @server.tool()
    def save_mode(
        profile: str,
        lens: str,
        mode: str,
        resolution_px: tuple[Px, Px] | None = None,
        sensor_width_mm: Mm | None = None,
        equivalent_focal_mm: Mm | None = None,
        source: str | None = None,
        zoom_from: Positive | None = None,
    ) -> dict[str, Any]:
        """Save a photo mode of a lens in a custom profile, such as 48mp or 2x.

        Give what differs from the default photo of the lens: resolution_px (width, height) when
        the photo has other pixels, and the part of the sensor it uses when that is not all of it,
        as sensor_width_mm or as the 35mm equivalent focal length, equivalent_focal_mm. The rest
        comes from the lens. A name that ends in mp must match the number of pixels. Never guess a
        value: source says where it comes from, such as a web page or a photo. zoom_from is the
        zoom at which the phone changes to this mode, such as 2 for a 2x made from the middle of
        the sensor; the profile needs a max_zoom first, from save_profile. A mode of that name is
        replaced and keeps its zoom_from unless you give another. With zoom_from and no size, only
        that changes, and the source when you give one. A built in profile cannot be changed; copy
        it with copy_profile first.
        """
        sizes = {
            "resolution_px": resolution_px,
            "sensor_width_mm": sensor_width_mm,
            "equivalent_focal_mm": equivalent_focal_mm,
        }
        old = profiles.load_lens(profiles_dir, profile, lens).modes.get(mode)
        values = _mode(old, sizes, zoom_from, source)
        saved = profiles.save_mode(profiles_dir, profile, lens, mode, values)
        return _saved(profiles_dir, saved, lens, mode)

    @server.tool()
    def copy_profile(profile: str, new_profile: str) -> dict[str, Any]:
        """Copy a device profile to a new name among your own, with all its lenses and modes.

        Use it to add to or change a built in phone. The copy does not change when the built in one
        is corrected in a later version. A name that is taken is an error.
        """
        path = profiles.copy_profile(profiles_dir, profile, new_profile)
        return {"profile": new_profile, "copied_from": profile, "path": str(path)}


def _same_lens(
    profiles_dir: Path, names: tuple[str, str], zoom_from: float | None, max_zoom: float | None
) -> profiles.Lens:
    if zoom_from is None and max_zoom is None:
        raise ValueError(
            "give the values of the lens, or zoom_from or max_zoom to change only those"
        )
    return profiles.load_lens(profiles_dir, *names).model_copy(update={"zoom_from": zoom_from})


def _mode(
    old: profiles.Mode | None, sizes: dict[str, Any], zoom_from: float | None, source: str | None
) -> profiles.Mode:
    if old and zoom_from and not any(sizes.values()):
        return old.model_copy(update={"zoom_from": zoom_from, "source": source or old.source})
    return profiles.Mode(**sizes, zoom_from=zoom_from, source=source or TYPED_BY_HAND)


def _saved(profiles_dir: Path, path: Path, lens: str, mode: str | None = None) -> dict[str, Any]:
    saved = profiles.load_lens(profiles_dir, path.stem, lens)
    values = saved if mode is None else saved.modes[mode]
    shown = saved if mode is None else profiles.load_lens(profiles_dir, path.stem, lens, mode)
    return {
        "profile": path.stem,
        "lens_name": lens,
        **({} if mode is None else {"mode": mode}),
        "values": values.model_dump(exclude_defaults=True),
        "sensor": shown.sensor_sizes(),
        "path": str(path),
    }
