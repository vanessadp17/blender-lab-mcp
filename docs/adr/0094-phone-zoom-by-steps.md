# 0094. Phone zoom by steps

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [2f406ae](https://github.com/vanessadp17/syren/commit/2f406ae494d2013243e00ab032857b65e3cf98e3), [0271853](https://github.com/vanessadp17/syren/commit/027185387a6d96e6fd826753ad4d3ea03b8be0f3), [e151504](https://github.com/vanessadp17/syren/commit/e151504fb6f49ef9adde833f6da558eea5b77208)

## Context

A phone zooms by changing to another lens, or to a crop of a large sensor, at set points, and enlarges the image in between. These points do not always follow from the lenses: the lens called `tele` on the Galaxy S21 is 28 mm equivalent, against 26 mm for its main lens.

## Decision

In a profile, a lens or a mode (0091) may have `zoom_from`, the zoom at which the phone changes to it, and the profile then has `max_zoom`. This is the format of 0097, which replaced the list of steps that this ADR first had. Two that start at the same zoom, a `zoom_from` without a `max_zoom`, and a `max_zoom` below the highest `zoom_from` are errors when the file is loaded or saved.

`optics` gets a third form (0089): `profile` with `zoom`, and optionally a smaller `resolution_px` for a preview. The zoom takes the lens or mode with the highest `zoom_from` that it reaches, and the rest is digital, `zoom` divided by `zoom_from`. With a lens from 5, 7x is that lens and 1.4x digital. The digital part narrows the sensor and keeps the number of pixels, enlarged as in 0093.

Zoom picks the lens and the mode, so giving them too, or a focal length or sensor width, is an error that says so. A phone without zoom values refuses `zoom` and names its lenses. A zoom below the first step or above the highest is an error that gives the range. The json of a render records `zoom` and `digital_zoom` beside the lens and mode that were picked, and they go when the camera gets other optics.

`save_profile` takes `zoom_from` and `max_zoom`, and `save_mode` takes `zoom_from`. A lens or mode that is saved again keeps its `zoom_from` unless another is given, because it says how the phone uses the lens and not what the lens is. Given without any values of the lens or mode, they change only the zoom, so the values and their source stay as they are. `list_profiles` shows the steps of each phone in order.

Working out the steps from the focal lengths was rejected because it is wrong for phones such as the S21. A zoom for cameras was rejected because 3x has no fixed meaning there. They use a focal length (0092), so a lens with a `range` takes no `zoom_from`.

## Consequences

A phone has no zoom until its values are sourced, as 0027 asks, but its lenses can still be chosen by name. Users can add them to a copy of the phone.
