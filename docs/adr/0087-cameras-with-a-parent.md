# 0087. Cameras with a parent

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [b44a74a](https://github.com/vanessadp17/syren/commit/b44a74a9aa1ce5ef4ad73d926a4fd60132efdcdc)

## Context

A camera on a rig, a tripod or a robot arm has to move with it, and an object that is built from parts gets its parent through `parent_name` (0023). A camera could not be given one through the tools. Its pose is already a world pose (0085), so a parent can be added without changing what a location or a rotation means.

## Decision

`create_camera` and `edit_camera` take `parent_name`, and so does a shot (0080). As in 0023, `location_mm` and `rotation_deg` stay world values: a camera that is parented does not move, whether it is made with a parent or given one later. Its parent matrix is set to the inverse of the parent, so the camera follows the parent from then on. An empty `parent_name` takes the camera off its parent and keeps its world pose. Leaving `parent_name` out keeps the parent the camera has.

A parent that does not exist is an error before anything changes, and so is a parent that is the camera itself or one of its children. `render_shots` checks each camera and the parent its shots give it with the cameras and targets, before the first render, so a parent that does not exist, the camera itself or one of its children renders nothing. A loop that only appears while the list runs, such as one shot mounting camera A on camera B and a later one mounting B on A, is found when that shot is posed, and stops the list there.

The pose of a camera that a shot list saves holds the name of its parent, and putting the camera back takes it off the parent a shot gave it, or on its old one again, before the world pose is written. A parent that no longer exists when the camera is put back is left out, and the camera stays where it was in the world. `list_cameras`, `create_camera` and `edit_camera` report `parent_name`, or null when there is none.

A camera that keeps its target is aimed at it again when it is posed, not when its parent moves. After a parent moves, the camera is where the parent took it and may no longer look at its target, until the next edit or shot.

## Consequences

A camera can be mounted on a moving object and a dataset can render from it, with the same tools as for a free camera. A shot can mount a camera on a rig for one view and put it back. The parent matrix of a camera that was parented in Blender by hand is kept when the pose changes and the parent is left out.
