# 0060. Where objects and surfaces are

- Status: Accepted
- Date: 2026-12-12
- Implemented: No
- Commits: none

## Context

A dataset says which pixels an object covers, and depth gives the distance of each pixel (0049). Neither says how far an object is to the right of the camera, or how far away the wall beside it is, which no pixel shows. Blender knows both. More such values will be wanted later, so it should be clear what they are measured from and to.

## Decision

`render_camera` gets a `spatial` switch, off by default, which adds two things to the json of a render. A layout file that uses one of their fields turns it on (0056). No further render is needed.

**Objects.** Each labelled object gets `center_mm`, the centre of its bounds in the world together with its parts without a label, the same parts its boxes cover. The layout fields follow from it and the camera in the json: `distance_mm` is the straight line from the camera to that centre, and `offset_mm` is split along the axes of the camera into `right`, `up` and `forward`. Left, down and behind are negative.

**Surfaces.** `nearby` holds the first surface that is hit in exactly one direction from the camera, with its distance, the name of the object and its label. It is null when nothing is hit. Surfaces without a label count too, because a wall seldom has one. Objects that are hidden from renders are passed through.

**Directions.** `right`, `left`, `up`, `down`, `forward` and `back` are the axes of the camera. A camera made here has no roll (0025), so `right` and `left` stay level when it tilts, but `up` and `down` tilt with it. `above` and `below` are therefore added as true vertical, for example for the height over the floor.

Distances are in millimetres. In a trial in Blender 5.3 with a tilted camera, a wall at 2000 mm was measured as 2000.0 mm, in a scene in metres and in one in millimetres.

## Consequences

A new measurement is one value in the json and one row in the table of fields. The distance to the centre of a large object says little about how near its surface is; `nearby` gives that along a direction, and the nearest point of an object can be added later. A ray is a line without width, so it can pass through a gap or hit a thin pole in front of a wall. Objects hidden in the viewport but not in renders are not hit. Renders made without the switch cannot be exported through a layout that needs it.
