# 0095. Video modes measured from a photo

- Status: Accepted
- Date: 2026-12-14
- Implemented: No
- Commits: none

## Context

Video often uses only a part of the sensor. Makers rarely publish how much, and it can change with the resolution, the frame rate and the stabilisation. A dataset for a model that works on video needs images with the same view.

## Decision

A video mode is a mode (0091) with its own sensor width and resolution, such as `video_4k30`. It gives still images framed like the video, enlarged as in 0093 where the sensor has fewer pixels.

Its sensor width is measured. A photo and a video are taken of the same object from one fixed spot with the same lens. The share of the image width that the object takes in the photo, divided by its share in a frame of the video, times the sensor width of the lens, is the width that the video uses. The source of the mode names the phone, the resolution, the frame rate, whether stabilisation was on, and the date.

The name without a suffix is the stabilisation the phone has by default, because that is how most videos are made. Another setting is a mode of its own, such as `video_4k30_nostab`.

`zoom` picks the mode itself (0094), so it does not go with a video mode. Video with a zoom is measured as a mode of its own too, such as `video_4k30_2x`.

The method and the measurements are in `docs/video_modes.md`. The source of a built-in mode links to that page, because the source of a built-in value starts with a link.

Typical crop factors were rejected because 0027 does not guess.

## Consequences

Only phones that were measured have video modes. The images do not show motion, the rolling shutter or the movement of the stabilisation. A measurement holds for the settings it was made with.
