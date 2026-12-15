# 0089. One argument for optics and one for the aim

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [508b52e](https://github.com/vanessadp17/syren/commit/508b52e5a02bab216b01524c77c141435a4944b3), [00312e8](https://github.com/vanessadp17/syren/commit/00312e8e034662b07a2df0a5b49c0b2bab36b235)

## Context

The camera tools describe optics and aim with nine flat arguments, and many combinations of them make no sense. Modes (0091) and zoom (0094) would add more. The checks are written by hand in two places, and the AI learns a rule only after it breaks it. `create_camera` also keeps the profile and lens names when the sensor is overridden, so the json can name a phone that did not make the image.

## Decision

`optics` and `aim` replace the flat arguments in `create_camera`, `edit_camera`, shots and `orbit_shots`. Each is one of a few forms with its own fields, and the schema of the tool shows them.

`optics` is one of:

- A lens of a profile: `profile`, `lens`, which is `main` when left out, and optionally `focal_length_mm`, `sensor_width_mm` and `resolution_px`.
- Own values: any of `focal_length_mm`, `sensor_width_mm` and `resolution_px`.

`aim` is one of `target_name` or `look_at_mm`, each with an optional `frame_offset_pct`, or, for an existing camera, `frame_offset_pct` alone, which keeps the target, or `rotation_deg`. `crop`, `f_number`, `focus_mm`, `parent_name` and `location_mm` go with every form and stay separate.

A profile replaces all optics of a camera. Own values change only what they name. Another sensor width, or another focal length on a fixed lens, removes the profile and lens names, because that phone has no such lens. Another resolution keeps the names, which allows a small preview through a real lens, but it must keep the shape of the frame. Another shape is a crop (0088).

A new camera with only a focal length is a full frame camera, 36 mm wide with 6000 x 4000 pixels, because that is what a focal length means when no sensor is named. The result reports the sensor.

This replaces the argument lists of 0025, 0080, 0083 and 0086 and the names of overridden lenses in 0027. The rest of those decisions stays. A table of arguments that exclude each other was rejected because the schema would not show it. Keeping the old arguments beside the new ones was rejected because it keeps the conflicts.

## Consequences

This is a breaking change: calls and saved shot lists from before must be rewritten. Cameras in saved projects still work. Zoom can be added as a form of its own. A few rules still need a check with its own message, such as a mode together with a sensor width. Nested arguments are a little easier to get wrong, so the tool texts show an example of each form.
