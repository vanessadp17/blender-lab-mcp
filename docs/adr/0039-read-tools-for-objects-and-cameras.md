# 0039. Read tools for objects and cameras

- Status: Accepted
- Date: 2026-12-11
- Implemented: Yes
- Commits: [73b8488](https://github.com/vanessadp17/blender-lab-mcp/commit/73b8488dfea2dfe0c706d3831080b5ca9690c904), [78765c3](https://github.com/vanessadp17/blender-lab-mcp/commit/78765c3b39aa884e7baae0facbb1e6509f3c1b88), [bf967bb](https://github.com/vanessadp17/blender-lab-mcp/commit/bf967bbe101cbf71000f240bf396530801fd893c), [83c703a](https://github.com/vanessadp17/blender-lab-mcp/commit/83c703ac6b1acf75cb0b2f3b6f95c691eb923cc0), [771e8ec](https://github.com/vanessadp17/blender-lab-mcp/commit/771e8ec091ec8c5a78c78f5cf08dddd88b2dc58a), [e0fda55](https://github.com/vanessadp17/blender-lab-mcp/commit/e0fda5560ed65a0f031ca1bdb554534c5e8e29df), [987444c](https://github.com/vanessadp17/blender-lab-mcp/commit/987444c5b78b70e71e40755208abe03c8d404084)

## Context

The server builds objects and cameras but cannot read a scene back except through execute_blender_code, which leaves units and coordinate frames to the caller. An AI needs to check what is in the scene, verify sizes after building, and know which cameras exist and how they are aimed before rendering.

## Decision

Three read-only tools live in one module pair, blender_side/inspect.py and tools/inspect.py. list_objects returns the name, type, parent and label of every object in the current scene. get_object returns one object's size, world position and world rotation with its parent and label. list_cameras returns every camera with its optics, world pose and aim.

Lengths are millimetres at any scene unit scale, as in ADR 0020. Positions and rotations are read from the world matrix, so they match the world-space location_mm that create_object takes and stay right for parented objects. Rotations are XYZ Euler angles in degrees. Lists come from the scene's objects, sorted by name so results are deterministic, and are wrapped in a dict because the bridge returns a dict. Camera aim, profile, lens, f-number and resolution are read from the custom properties create_camera stores, and are null for a camera made another way. An unknown object name is an error, and an empty name is rejected before Blender is called.

The blender-side module repeats the few lines that read a pose or a camera instead of importing render.py, because blender-side code is sent as one self-contained module.

## Consequences

Sizes can be verified against create_object at any time, not only in its own result. Objects outside the current scene are not listed. Cameras made by hand list their optics and pose but no aim or profile.
