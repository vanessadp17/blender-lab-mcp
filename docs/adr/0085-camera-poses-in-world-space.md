# 0085. Camera poses in world space

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [f9e33e7](https://github.com/vanessadp17/syren/commit/f9e33e7d53d2a7b65d47a0813f0fc49ce859a867)

## Context

Posing a camera (0080) reads and writes the location and rotation that Blender stores for the object. Those are relative to its parent. For a camera without a parent they equal the world pose, so nothing showed. A camera with a parent, for example one mounted on a rig, was put at the wrong place by `render_shots`, aimed from the wrong point, and restored to a pose that was not its own. 0023 already keeps positions in the world for objects, and `move_object`, `rotate_object` and `list_cameras` read and write the world matrix.

## Decision

`pose_camera`, the state it saves and `restore_camera` work with the world pose of the camera. Its location is the translation of its world matrix, and its rotation the XYZ Euler angles of that matrix. `location_mm`, `rotation_deg`, the aim and the reported `location_mm` are world values, as in 0025 and 0080. A pose is written back through the world matrix, which keeps the scale of the camera, so a parent that moved or turned changes nothing about where the camera ends up.

A camera without a parent keeps its stored location and rotation as they are, so a render stays bit for bit what it was and no precision is lost in a round trip through the matrix.

## Consequences

A camera that is parented outside syren, for example with `execute_blender_code`, is posed and restored correctly. Only the pose of a camera is covered: giving a camera a parent through the tools is a later change. A target that keeps its offset is aimed at again from the world position, and a parent that moves afterwards moves the camera, with its aim drifting until it is posed again.
