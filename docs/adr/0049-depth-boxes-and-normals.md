# 0049. Depth, boxes and normals

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [609c42e](https://github.com/vanessadp17/blender-lab-mcp/commit/609c42edcd1668fb679a42e2c7d286bc014dfde5), [637c484](https://github.com/vanessadp17/blender-lab-mcp/commit/637c484a740aeedf20ea402f2331e37a9edc0136), [80c0c87](https://github.com/vanessadp17/blender-lab-mcp/commit/80c0c8739fbf94024819cbfa60a80b9ddfc27832), [da9cbf4](https://github.com/vanessadp17/blender-lab-mcp/commit/da9cbf40407887b54453c2acdbcffbdd2c166c8b), [1f3a3f8](https://github.com/vanessadp17/blender-lab-mcp/commit/1f3a3f87ebf016e5d196edbe2d3f9cf233ccbe79), [68777c8](https://github.com/vanessadp17/blender-lab-mcp/commit/68777c8404c766d8010c490e3e0333ff736b5b86), [7a7d740](https://github.com/vanessadp17/blender-lab-mcp/commit/7a7d74002f976d5cb77a3b25bd0a88c3563f7c1e), [0fa3272](https://github.com/vanessadp17/blender-lab-mcp/commit/0fa32720a61a428136cb77fe6e6e86d054475d84)

## Context

A render of a labelled scene comes with two masks (0044). Some models also learn the distance of each pixel, a box around each object, or the direction of each surface. Blender knows all three exactly. Not every dataset needs them, and each costs time or space.

## Decision

`render_camera` takes three switches, `depth`, `normals` and `boxes`, all off by default. What was asked for is listed in the json of the render, and files that were not asked for are null there.

Depth is `NNNN_depth.png`, 16-bit grey, in steps of 0.5 mm, and the json gives that step as `depth_unit_mm`. It is measured along the viewing direction of the camera and not along the ray, so it fits the pinhole intrinsics in the json. Zero means no surface, or one farther than 32.77 m, the most 16 bits hold at that step. Steps of 1 mm would reach 65.5 m, but precision matters more than range for indoor scenes. EXR has neither limit, but Pillow cannot open it.

Normals are `NNNN_normals.png`, 8-bit colour, relative to the camera: red is right, green is up and blue points towards the camera, each stored as (n + 1) / 2. These are the axes of the camera matrix in the json. Mid grey means no surface. Pillow reads no 16-bit colour PNG, and 8 bits are exact to about half a degree.

Boxes are added to the objects in the json as `[left, top, right, bottom]` in pixels from the top left corner of the image, where right and bottom are the first column and row after the object. `box_px` holds the visible pixels and is read from the object mask, so the two always agree. `full_box_px` holds the whole object, also where it is hidden or outside the image, and needs the open scene. It projects every vertex of the object, because the corners of its bounds would leave a gap around a cylinder. `box_px` is null when nothing is visible, and `full_box_px` when there is no geometry or part of it is level with or behind the camera.

A box covers what the object mask gives to that object: itself and its parts without a label. A part with its own label has its own box. The boxes of a whole are joined through `parent_id`; the reverse would not be possible.

Depth and normals are rendered like the masks, from a copy of the scene with one sample at the centre of each pixel and no depth of field. They do not need labels.

## Consequences

Each of depth and normals adds one quick render. Depth cannot be used for large outdoor scenes. Depth and normals stop at the first surface that is not transparent, so glass counts as a surface. Normals include the smoothing and bump maps of a material. The full box uses the modifiers as the viewport shows them, which can differ a little from the render.
