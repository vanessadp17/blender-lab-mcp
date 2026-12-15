# 0092. Lenses with a zoom range

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [c3a7090](https://github.com/vanessadp17/syren/commit/c3a7090b345b8189cf995af9986ef22e2793601a), [778bddd](https://github.com/vanessadp17/syren/commit/778bdddd7a8afa8b66066cdf2b51858df68b89dc)

## Context

A zoom lens of a camera covers a range of focal lengths, such as 24 to 70 mm, and many let in less light at the long end. A lens in a profile has one focal length and one f-number (0027).

## Decision

A lens may have a `range` in place of `focal_length_mm` and `f_number`, in the form of 0097: at least two focal lengths from the wide end to the long end, each with the widest f-number there. The wide end is used when no focal length is given. Two points with the same f-number mean that it is the same between them. A range needs `sensor_width_mm`, and so does a mode of such a lens (0091) that uses part of the sensor, because a 35mm equivalent belongs to one focal length.

`focal_length_mm` in `optics` (0089) zooms such a lens. Outside its range is an error. Inside it, the camera keeps its profile and lens names, also when an edit or a shot gives only the focal length. If the profile of the camera is gone, it only loses those names, as with a fixed lens.

Between two points with different f-numbers, the caller must give `f_number`. Elsewhere an edit that gives only the focal length keeps the f-number of the camera, unless the lens cannot open that wide there, and then it takes the widest one. A profile in `optics` replaces all optics (0089), so it takes the widest one too.

`profile_from_photo` saves one fixed lens, because a photo shows one focal length. It reads a mode of a zoom lens at the focal length of the photo.

Working out f-numbers between two points was rejected, because lenses change them in steps of their own and 0027 does not guess.

## Consequences

A lens no longer always has a `focal_length_mm` and `f_number` of its own, so code asks it for them. A camera body and its lens are one profile, so the same lens on two bodies is written twice.
