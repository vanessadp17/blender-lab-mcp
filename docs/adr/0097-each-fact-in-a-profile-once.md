# 0097. Each fact in a profile once

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [6aa66b5](https://github.com/vanessadp17/syren/commit/6aa66b506b44aced78aa00a4c730cf403ebbc924), [c3a7090](https://github.com/vanessadp17/syren/commit/c3a7090b345b8189cf995af9986ef22e2793601a), [2f406ae](https://github.com/vanessadp17/syren/commit/2f406ae494d2013243e00ab032857b65e3cf98e3)

## Context

A lens held its sensor width, its 35mm equivalent focal length and how the width was found (0027). In all 38 built-in lenses the width was worked out from the equivalent, so the file held one measurement twice and a check that the two agree. The zoom range of 0092 would write the wide end three times, and the zoom steps of 0094 would name lenses and modes that may not exist. The camera tools now take arguments that cannot contradict each other (0089), and a profile file should not either.

## Decision

A lens gives the size of its sensor as `equivalent_focal_mm` or as `sensor_width_mm`, one of them, and Syren works out the other. A lens read from EXIF has the equivalent, because that is what the photo holds. `sensor_width_from` and the five percent check are removed, and `source` says where a value comes from. The results of `save_profile` and `profile_from_photo` show both sizes, to compare with a spec sheet.

The parts that are not built yet follow the same rule:

- A mode (0091) may give the size of its sensor in the same two ways.
- A zoom lens has a `range`, a list of points with a focal length and the widest f-number there, in place of `focal_length_mm` and `f_number`. Its ends are the first and last point, and the first is used when no focal length is given. It needs `sensor_width_mm`, because an equivalent belongs to one focal length. This replaces `focal_range_mm` and `apertures` in 0092.
- A lens or mode of a phone says where it takes over with `zoom_from`, and the profile has `max_zoom`. This replaces the list of steps and `save_zoom` in 0094. Steps are then always in order and never name a missing lens.

A file in the old format is refused with an error that names the file and the fields to delete. Reading both formats was rejected, because it would keep the contradictions that this removes. 0092 rejected a range in place of the single focal length, because readers of a lens would meet two shapes. They now ask the lens for its sizes and do not read its fields, so that reason is gone.

## Consequences

Custom profiles from before must be edited or saved again. The built-in lenses give the same cameras, with a sensor width that differs by less than 0.02 percent from the rounded one. A typing error in a focal length is no longer caught by a second value in the file, so the sizes in the result of a save, and a range test of the built-in lenses, take that place. A lens or mode can take over at only one zoom.
