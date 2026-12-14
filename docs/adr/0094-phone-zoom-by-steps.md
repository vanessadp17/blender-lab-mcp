# 0094. Phone zoom by steps

- Status: Accepted
- Date: 2026-12-14
- Implemented: No
- Commits: none

## Context

A phone zooms by changing to another lens, or to a crop of a large sensor, at set points, and enlarges the image in between. These points do not always follow from the lenses: the lens called `tele` on the Galaxy S21 is 28 mm equivalent, against 26 mm for its main lens.

## Decision

A profile may have a `zoom` section with a source, the highest zoom and a list of steps. A step has `from`, the zoom where it starts, a lens and optionally a mode (0091) for a crop of the sensor. Loading checks that the steps are in order and that their lenses and modes exist.

`optics` gets a third form (0089): `profile` with `zoom`, and optionally a smaller `resolution_px` for a preview. The zoom takes the last step that it reaches, and the rest is digital, `zoom` divided by `from`. With a step from 5, 7x is that lens and 1.4x digital, enlarged as in 0093.

Zoom picks the lens and the mode, so giving them too, or a focal length or sensor width, is an error that says so. A phone without steps refuses `zoom` and names its lenses. A zoom below the first step or above the highest is an error that gives the range. The json records the zoom, the lens and mode it picked and the digital part. `save_zoom` writes the section, with the same fields and checks as the file, and `list_profiles` shows it.

Working out the steps from the focal lengths was rejected because it is wrong for phones such as the S21. A zoom for cameras was rejected because 3x has no fixed meaning there. They use a focal length (0092).

## Consequences

A phone has no zoom until its steps are sourced, as 0027 asks, but its lenses can still be chosen by name. Users can add the steps to a copy of the phone.
