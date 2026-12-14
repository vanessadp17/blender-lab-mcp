# 0092. Lenses with a zoom range

- Status: Accepted
- Date: 2026-12-14
- Implemented: No
- Commits: none

## Context

A zoom lens of a camera covers a range of focal lengths, such as 24 to 70 mm, and many let in less light at the long end. A lens in a profile has one focal length and one f-number (0027).

## Decision

A lens may have `focal_range_mm`, with its two ends, and `apertures`, a list of focal lengths with the widest f-number there, which includes both ends. `focal_length_mm` and `f_number` stay required and describe the wide end, which is used when no focal length is given. The check of the sensor against the 35mm equivalent therefore works as before. Without `apertures` the f-number is the same over the whole range.

`focal_length_mm` in `optics` (0089) zooms such a lens. Outside its range is an error. Inside it, the camera keeps its profile and lens names, also when an edit gives only the focal length.

Between two points with different f-numbers, the caller must give `f_number`. Elsewhere the camera keeps its f-number, unless the lens cannot open that wide there, and then it takes the widest one.

Working out f-numbers between two points was rejected, because lenses change them in steps of their own and 0027 does not guess. Giving the range in place of `focal_length_mm` was rejected, because every reader of a lens would have to handle two shapes.

## Consequences

The wide end is written twice, and loading checks that both agree. A camera body and its lens are one profile, so the same lens on two bodies is written twice.
