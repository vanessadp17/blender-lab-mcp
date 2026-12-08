# 0026. Renders as numbered images with metadata

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

A render is only useful for a dataset with the camera that made it, and more image formats will be wanted later. Renders take far longer than the other calls, a render engine may or may not have a GPU or an OpenGL context, and a camera made earlier must not be rendered at the resolution of a camera made later.

## Decision

render_camera renders the scene camera or a named camera and writes out/<project>/<NNNN>.<ext> with out/<project>/<NNNN>.json beside it. The project is the stem of the saved blend file, or untitled. The number is the highest existing one in that folder plus one, and files are never overwritten. There is one json per image, not a shared file, so nothing is rewritten, deleting an image takes its metadata with it and parallel sessions cannot corrupt each other. The json holds the camera pose in millimetres, its optics, pixel intrinsics, the engine, the samples and the aim.

Formats live in a registry of an enum and a table of Blender's format name, extension and the options each takes with their ranges. A new format is one enum member and one row, and an option a format does not take is rejected before Blender is called. The engine is an argument, cycles, eevee or workbench, with cycles on the CPU as the default and a device argument for the GPU.

create_camera stores its resolution and its aim as custom properties on the camera, and the render reads them back, so each camera renders at its own resolution. Blender writes the files directly into the server's out directory, so Blender must run on the same machine, and the server fails the call if the image is missing or empty. Renders get their own socket timeout, render_timeout, instead of the 30 second default.

Tests that need a GPU or an OpenGL context carry the gpu marker and are skipped when CI is set, so GitHub Actions renders on the CPU with cycles and a developer machine also tries the GPU, eevee and workbench.

## Consequences

Adding a format is a small change, and a combined metadata index can be built from the folder when the dataset step needs one. A remote Blender host is not supported for renders. Each render is a few files, and the GPU paths are only exercised on a developer machine.
