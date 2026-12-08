# 0025. Camera aimed by frame offset

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [548889d](https://github.com/vanessadp17/blender-lab-mcp/commit/548889dae5a0d7f9e2a78d8f057bb47a01112f34), [4222ecf](https://github.com/vanessadp17/blender-lab-mcp/commit/4222ecf7ea322d2e78e8ee1f5cad75190580f6b9), [d92dab9](https://github.com/vanessadp17/blender-lab-mcp/commit/d92dab975adbd621c99ae09e24d3006653eabc72), [6c6fb41](https://github.com/vanessadp17/blender-lab-mcp/commit/6c6fb4193237dd1c56cb746b54b201a65a27c365)

## Context

Renders must keep an object at a chosen place in the image, often off centre but never cropped, and the place is read from a picture, not computed from millimetres. Real devices have a fixed lens centred on the sensor, so the camera cannot shift its lens to place the object.

## Decision

create_camera takes a focal length and a sensor width in millimetres plus the resolution. Sensor height follows from the resolution aspect, so a cropped sensor mode is given by its cropped width. The camera is aimed at the bounding box centre of target_name, since the origin of a primitive is its base centre, or at a world point look_at_mm, exactly one of them. frame_offset_pct is where the target lands, as a percent of the half frame from the image centre, with 100 at an edge. The camera is rotated to hit that offset with zero roll, yaw about world z after a pitch about its own x axis, and becomes the scene camera. The result reports where the target landed, read back through the live camera matrix, and for an object the percent bounds of its box and whether all of it is in the frame. The host fails the call when the optics or the landing offset differ from the request.

## Consequences

An offset read off an image can be passed as it is. A target straight above or below the camera cannot sit off centre without roll, and that is an error. Cropping is reported and not refused, so the caller can widen the lens or step back. Device profiles will fill the optics arguments later.
