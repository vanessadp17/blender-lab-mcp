# 0086. A tool that edits a camera and keeps the change

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [2c11a5a](https://github.com/vanessadp17/syren/commit/2c11a5ace4e7a0c695cb1ec94316414e14e0c8ff)

## Context

A camera can be changed after it is made only inside a shot list (0080), and a shot list puts every camera back after its last shot. The AI that wants to move a camera, aim it at something else or give it another lens, and keep that, has `create_camera`, which needs every argument again and replaces the camera, or `move_object` and `rotate_object`, which know nothing of its target, focus, profile or framing.

## Decision

`edit_camera` changes an existing camera and keeps the change. It takes the fields of a shot (0080) under the camera's `name`: `location_mm`, an aim with `target_name` or `look_at_mm` and `frame_offset_pct`, or `rotation_deg`, optics by `profile` and `lens` or by `focal_length_mm`, `sensor_width_mm` and `resolution_px`, and `f_number` and `focus_mm`. What it leaves out stays, and the same rules apply as in a shot: a camera that keeps its target is aimed at it again after it moves, `rotation_deg` drops the target, and other optics without a profile drop the profile and lens the camera had.

It is `pose_camera` and nothing else. The tool builds a shot, so a shot and an edit are checked and resolved by the same code, and the checks that a shot list makes on the result are made here too: the host fails the call when the place or the optics Blender reports differ from the request. The result is the camera as `pose_camera` reports it, with where the target landed and whether all of it is in the frame, as 0025 asks of `create_camera`, and without the saved earlier state, because nothing is put back. An edit that gives nothing to change, a rotation together with an aim, and a lens without a profile are errors before Blender is called. Unlike a render, the call has the change mark (0054), because it changes the scene.

## Consequences

An edit takes one call to Blender, and a camera can be moved, aimed and given another lens in one call and left there. The camera is not made the scene camera, as in a shot. A name that is not a camera, or a target that does not exist, is found by Blender and reported as an error that leaves the camera as it was. Parenting a camera and the pose of a camera that has a parent are separate changes.
