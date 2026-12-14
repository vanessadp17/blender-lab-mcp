# 0026. Renders as numbered images with metadata

- Status: Accepted
- Date: 2026-12-08
- Implemented: Yes
- Commits: [8dfa352](https://github.com/vanessadp17/blender-lab-mcp/commit/8dfa352c99acf28c04a0d8755c36ae873d3eeec1), [3b55da3](https://github.com/vanessadp17/blender-lab-mcp/commit/3b55da332870dd6208c7e5a4981091c2199904e0), [35cdf8b](https://github.com/vanessadp17/blender-lab-mcp/commit/35cdf8bf46a516e0924b70cefb98a1efadd66fab), [5b1a7a3](https://github.com/vanessadp17/blender-lab-mcp/commit/5b1a7a3a154a88db93c579eaf682cc7d0235a968), [63e05ad](https://github.com/vanessadp17/blender-lab-mcp/commit/63e05ad440251b1044c926f6ac5b7c81b2ffd77b), [a307a46](https://github.com/vanessadp17/blender-lab-mcp/commit/a307a467dd8318188230aa2442963711a0d12c67), [e587dcc](https://github.com/vanessadp17/blender-lab-mcp/commit/e587dccc8528b788e46680aa6033d73ff8493dd4), [40af76e](https://github.com/vanessadp17/blender-lab-mcp/commit/40af76ec7b659a6bf396025923a32b68eea56aeb)

## Context

A render is only useful for a dataset with the camera that made it, and more image formats will be wanted later. Renders take far longer than the other calls, a render engine may or may not have a GPU or an OpenGL context, and a camera made earlier must not be rendered at the resolution of a camera made later.

## Decision

render_camera renders the scene camera or a named camera and writes out/<project>/<NNNN>.<ext> with out/<project>/<NNNN>.json beside it. The project is the stem of the saved blend file, or untitled. The number is the highest existing one in that folder plus one, and files are never overwritten. There is one json per image, not a shared file, so nothing is rewritten, deleting an image takes its metadata with it and parallel sessions cannot corrupt each other. The json holds the camera pose in millimetres, its optics, pixel intrinsics, the engine, the samples and the aim.

Formats live in a registry of an enum and a table of Blender's format name, extension and the options each takes with their ranges. A new format is one enum member and one row, and an option a format does not take is rejected before Blender is called. The engine is an argument, cycles, eevee or workbench, with cycles on the CPU as the default and a device argument for the GPU.

create_camera stores its resolution and its aim as custom properties on the camera, and the render reads them back, so each camera renders at its own resolution. Blender writes the files directly into the server's out directory, so Blender must run on the same machine, and the server fails the call if the image is missing or empty. Renders get their own socket timeout, render_timeout, instead of the 30 second default.

Tests that need a GPU or an OpenGL context carry the gpu marker and are skipped when CI is set, so GitHub Actions renders on the CPU with cycles and a developer machine also tries the GPU, eevee and workbench.

## Consequences

How a number is taken is replaced by 0084. Adding a format is a small change, and a combined metadata index can be built from the folder when the dataset step needs one. A remote Blender host is not supported for renders. Each render is a few files, and the GPU paths are only exercised on a developer machine.
