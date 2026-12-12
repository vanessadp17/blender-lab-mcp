# 0040. Edit tools for objects and the scene

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [70686ab](https://github.com/vanessadp17/blender-lab-mcp/commit/70686abceec18c6a5933a8a7d93b088756640522), [84645ec](https://github.com/vanessadp17/blender-lab-mcp/commit/84645ecd08a7091d8c7481d7d7dd2b04161f1cec), [24693a8](https://github.com/vanessadp17/blender-lab-mcp/commit/24693a83020e8279bcd49898a97f882e036f7927), [bc421cd](https://github.com/vanessadp17/blender-lab-mcp/commit/bc421cd3a742b6d51c29e5c99159f0b365574f81), [9012fd9](https://github.com/vanessadp17/blender-lab-mcp/commit/9012fd9ca4485f0ae75af0c7b2d5b2ca3d816843), [c2261d2](https://github.com/vanessadp17/blender-lab-mcp/commit/c2261d2db64d07ac2920780632ce672834b44192), [9cd5202](https://github.com/vanessadp17/blender-lab-mcp/commit/9cd52023c68797461856b94358d5733a50108d98)

## Context

A scene built with create_object can only be changed by starting over or by writing raw bpy code. An AI arranging a scene needs to move, turn and remove parts, and to start from an empty scene, while keeping the guarantees the build tools give: millimetres at the API, world positions, and readback of what Blender actually did.

## Decision

move_object sets an object's world position in millimetres, rotate_object sets its world rotation as XYZ Euler angles in degrees about its origin, and both keep the rest of its world transform. They write the world matrix, so they work the same for parented objects, and children follow because they stay parented. Each returns the object read back from Blender, and the tool fails when the readback differs from the request. A rotation is read back in the Euler form closest to the request, so an equivalent triple such as a 120 degree pitch is not reported as a flipped one.

delete_object removes one object. By default its direct children are unparented and keep their world transform, so nothing else moves, as with parenting in ADR 0023; with_children removes every descendant as well. clear_scene removes every object in the current scene, cameras and lights included, and keeps scene settings such as unit scale, render resolution, engine and world. Both remove mesh, camera and light data left without users, and both report what they removed, failing when anything that should be gone remains.

Edits live with create_object in blender_side/objects.py and tools/objects.py. The blender-side module repeats the few lines that read a pose instead of importing inspect.py, because blender-side code is sent as one self-contained module.

## Consequences

Scenes can be adjusted step by step and verified after each step. Rotations are absolute, so turning by an amount needs the current rotation from get_object first. Deletion and clearing cannot be undone through the tools.
