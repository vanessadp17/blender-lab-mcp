# 0027. Device profiles with geometry and aperture

- Status: Accepted
- Date: 2026-12-08
- Implemented: Yes
- Commits: [96ac15e](https://github.com/vanessadp17/blender-lab-mcp/commit/96ac15e25bab4741c4ffd416a96e42de5f5eec4e), [f67b11b](https://github.com/vanessadp17/blender-lab-mcp/commit/f67b11b6fe3bca90203908418e9ce9c8d8559786), [68ee3c7](https://github.com/vanessadp17/blender-lab-mcp/commit/68ee3c74163741999a383325de81a891b9d481ef), [80861f4](https://github.com/vanessadp17/blender-lab-mcp/commit/80861f49e775d7b86bbefb110ea5e683ab0cee88), [c02e097](https://github.com/vanessadp17/blender-lab-mcp/commit/c02e0979872e0318adbb1ca949324fcfdb7b6645), [a5e8f5f](https://github.com/vanessadp17/blender-lab-mcp/commit/a5e8f5fdcfb07bd9bf6b7077bc96eee705e20db3), [23b7da9](https://github.com/vanessadp17/blender-lab-mcp/commit/23b7da97f539f6583025114455fb85d7aa52eae3), [32c3062](https://github.com/vanessadp17/blender-lab-mcp/commit/32c306261ccaa23f516d14dbfb4af5eb1c38f1fc), [e83c996](https://github.com/vanessadp17/blender-lab-mcp/commit/e83c996fed1f39206153b9c816916a4e1b642651), [1bb205e](https://github.com/vanessadp17/blender-lab-mcp/commit/1bb205e34982682bbd4a185021a02ee43810116e)

## Context

Renders should look like pictures taken with a real phone. Spec sheets give the 35mm equivalent focal length, the aperture and the pixel size, but Apple does not publish physical sensor sizes or real focal lengths. A photo straight from the phone does record them: the EXIF holds FocalLength, FocalLengthIn35mmFormat, FNumber and the pixel size. What a phone does to the picture afterwards, such as tone mapping, HDR, noise reduction and sharpening, is proprietary and cannot be measured from a spec sheet.

## Decision

A device profile is one json file per device in assets/profiles, holding named lenses such as main, ultrawide and tele. Each lens has the physical focal length, the 35mm equivalent, the sensor width, the default photo resolution, the f-number, how the sensor width was found and a source. The sensor width is derived from the EXIF focal length and the 35mm equivalent, and loading rejects a lens whose equivalent does not match its sensor within five percent, which catches typos. Every value names the real photo it was read from, and a value that could not be sourced is left out and not guessed.

create_camera takes a profile and a lens, with explicit optics overriding the profile, and stores the profile, lens and aperture on the camera so the render metadata records them. The f-number drives the depth of field, focused on the aim target or on a given distance. No lens distortion is added, because phones correct it in software before saving.

Custom profiles live in assets/profiles/custom and cannot reuse a built-in name. They are made from the EXIF of a jpeg from the real device, or from typed values, and a profile can hold several lenses added over time.

The approximate device look is deferred. It would cover exposure, tone mapping, HDR, sensor noise, vignetting, chromatic aberration and jpeg compression per device. It can only be tuned by eye, so it needs calibration photos of known scenes from the real phone to be worth more than a guess, and it gets its own decision when that data exists.

## Consequences

Geometry and depth of field match the real lens, while colour, contrast and noise do not yet match the phone. Sensor widths inherit the rounding of the integer 35mm equivalent, about two percent. Only the default photo mode of each lens is described, not alternative resolutions, video or crop modes. Adding a device is a json file with sourced values, and reading EXIF adds Pillow as a dependency.
