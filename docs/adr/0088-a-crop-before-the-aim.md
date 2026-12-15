# 0088. A crop before the aim

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [dddf469](https://github.com/vanessadp17/syren/commit/dddf4697f894680d162957ad832f1f728ae20140), [b33a766](https://github.com/vanessadp17/syren/commit/b33a7660f18eb5c267e2c327caae5f98a2707ea8), [a0a2a4b](https://github.com/vanessadp17/syren/commit/a0a2a4bfa938979f01996dbe813ae1280fb8febd), [8fd950f](https://github.com/vanessadp17/syren/commit/8fd950fdedf53898d8455fa7ce02a32b8a2c4d2b)

## Context

Phones and cameras cut the image of the sensor to other shapes, such as 16:9 or a square. With the tools this takes a sensor width and a resolution that fit each other (0025), worked out by hand, and the json of the render does not say that the image is a crop. The aim depends on the shape of the frame, so cutting the image after the render would move the target away from its frame offset.

## Decision

`create_camera`, `edit_camera`, a shot (0080) and `orbit_shots` (0083) take `crop`, in one of three forms: `{"aspect_ratio": [16, 9]}`, where the ratio may also be one number such as 1.7778, `{"size_px": [2000, 1500]}`, or `"none"` for the full frame. The ratio is width divided by height, and gives the largest area of that shape, rounded to the nearest pixel. One argument with three forms cannot hold two crops at once.

A crop is centred, because the lens is centred on the sensor (0025). It cuts and never stretches: a pixel keeps its size on the sensor, so the sensor width shrinks with the width in pixels. It applies before the aim, so `frame_offset_pct` is a percent of the cropped image and 100 is its edge.

The full frame and the crop are kept on the camera. A new crop starts from the full frame and not from the last crop, and `"none"` brings the full frame back. A camera that gets another lens or resolution keeps its crop: a ratio is fitted to the new frame, and a size that does not fit is an error that says how to fix it. It is not shrunk, because the caller asked for an exact size. An edit of only the crop keeps the profile and lens of the camera. A camera whose sensor was changed by hand in Blender counts as not cropped. A shot list puts the crop back with the rest of the camera.

The server works out the optics in one module without MCP (0076), which replaces the separate lookups of `create_camera` and of shots. Each shot builds on the one before it, so the server works through the whole list first, and a crop that does not fit in any shot renders nothing. The json of a render, `list_cameras` and the results of the camera tools hold the full frame and the crop.

Cropping the finished image was rejected because the frame offset would be wrong. A crop off centre was rejected because it would need a shifted lens.

## Consequences

An image has fewer pixels after a crop. The offset places the centre of the target, so a large target can still be cut off, which is reported and not refused as in 0025. An edit that changes the crop, the sensor or the resolution takes one more call to Blender, to read the full frame.
