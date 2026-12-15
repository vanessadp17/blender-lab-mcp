# 0083. Orbit shots

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [43f41cf](https://github.com/vanessadp17/syren/commit/43f41cfeb64ae46212e96f5b84ddb515650fade7), [1ed4f1e](https://github.com/vanessadp17/syren/commit/1ed4f1e3565a320273cb2a2634c38e51f0bc5e93)

## Context

A dataset of one object wants it seen from all around: the same distance and height, at even angles. Writing such a shot list (0080) by hand means working out each position with sines and cosines, which an AI does badly and a person does slowly.

## Decision

`orbit_shots` returns a shot list and renders nothing. The AI can look at it, change it or join it with another, and then pass it to `render_shots`. The list is plain data, as 0080 asks. The generator is the function `orbit` in `syren.shots`, which imports nothing from MCP, so the command line and a remote client can use it too.

The orbit goes around the target: `target_name`, whose bounding box centre is asked from Blender in one call that only reads, or `look_at_mm`. Each shot keeps `target_name` or `look_at_mm`, so the camera aims at the target as in `render_shots`, and an object that moved is followed.

- `distance_mm` is the distance from the centre of the target to the camera, measured level, along the floor.
- `height_mm` is the height of the camera above the floor, z = 0, and not above the target. Both are millimetres that can be measured in a real room.
- `count` shots are spread evenly over `span_deg`, 360 by default, starting at `start_deg`, 0 by default. At 0 the camera stands on the -Y side of the target and looks along +Y. Angles grow counterclockwise seen from above, so 90 is on the +X side.
- A full circle does not repeat its first view: 8 shots stand 45 degrees apart. A smaller span is an arc that includes both ends: 5 shots over 180 degrees stand at 0, 45, 90, 135 and 180. One shot stands at `start_deg`.
- `count` is at most 1000, and `span_deg` is more than 0 and at most 360.

Optional fields of a shot are copied into every shot: `frame_offset_pct`, `profile` and `lens` or `focal_length_mm`, `sensor_width_mm` and `resolution_px`, `f_number`, `focus_mm` and `split`. Two orbits with other lenses can then be joined into one list. Each shot is checked as `render_shots` checks it, so an orbit that `render_shots` would refuse is refused here already. Positions are rounded to a thousandth of a millimetre.

## Consequences

An orbit of one object is one call to make and one to render. An orbit is level: a dome of views takes several orbits at other heights, joined into one list. The target's centre is read when the list is made, so an object moved before rendering is still aimed at, but the camera is no longer at `distance_mm` from it. A profile or lens that does not exist is only found by `render_shots`.
