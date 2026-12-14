# 0093. Renders enlarged to the output size

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [c9dde73](https://github.com/vanessadp17/syren/commit/c9dde7357ed5373a226fe01de98a478d5312e1f0), [654e35e](https://github.com/vanessadp17/syren/commit/654e35ec5e8a41677237c359cf38580fd22f2f07)

## Context

Digital zoom (0094) and some modes (0091) use part of the sensor and enlarge it to the normal size of a photo. A render at that size has more detail than the phone can have, because Blender renders every pixel.

## Decision

When a mode or a zoom narrows the sensor of a profile, the image is rendered with the pixels that the sensor has in that part, if those are fewer than the output has, and the server enlarges it afterwards. The number of pixels comes from the sharpest mode of the lens that uses its full width, where a width within one percent counts as full because 35mm equivalents are rounded. A phone with a 48 MP mode therefore has 4032 pixels across at 2x, and nothing is enlarged when the output is 4032 wide.

The image is enlarged smoothly. Object masks, depth and normals are enlarged by repeating pixels, because a blend of two ids or two distances is a wrong value. The label mask and the visible boxes are then made from the enlarged object mask, as the server does already (0056, 0059). The intrinsics and the full boxes are scaled. The json holds the size of the image and the size it was rendered at. A jpeg is rendered as a png first, so it is compressed once.

Blender writes a json that is true for the size it rendered, and the server changes it after the files. A render that is cut off by a timeout is then small but not wrong.

A crop, own values and a small preview are never enlarged. A preview is small when it has fewer pixels than that part of the sensor.

Rendering at the output size was rejected because it hides what zoom does to detail. Enlarging in Blender was rejected because the server already makes the label mask and the boxes.

## Consequences

Zoomed images take less time to render. The edges of their masks have steps as large as a pixel of the sensor. The detail is an estimate, because a 48 MP sensor does not separate 48 million points, so an image can still be sharper than a real one. Noise, noise reduction and sharpening belong to the image look of the phone, which 0027 defers.
