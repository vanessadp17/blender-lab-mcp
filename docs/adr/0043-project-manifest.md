# 0043. Project manifest

- Status: Accepted
- Date: 2026-12-11
- Implemented: Yes
- Commits: [d466af1](https://github.com/vanessadp17/blender-lab-mcp/commit/d466af131c5ed729b20dfc0c05ac75480c57c8df), [af02d5f](https://github.com/vanessadp17/blender-lab-mcp/commit/af02d5f38ca40d9ccd55194472aa4d2a7ac3309d)

## Context

A project has its own folder (0042), but only Blender can read what is in the scene file. Other tools, such as the dataset index, and an AI opening a project need a few facts about it without a running Blender, and nothing recorded which phone a project is shot with.

## Decision

`manifest.json` sits in the project folder beside the scene, not with the renders, so wiping renders does not delete it. It holds a format version, the name, when it was first written, the API's unit, the Blender version that last saved the project and an optional default device profile. `new_project`, `save_project` and saving from the question in 0042 write it, unless syren never changed the file (0054), and `open_project` returns it, so an AI knows which profile to pass to `create_camera`. `create_camera` itself does not read it.

The file is replaced in one step, so a reader never sees half of it, and fields it does not know are kept, so later features can add their own. A manifest that cannot be read, or has a newer format, never stops a scene from opening or saving: it is left as it is and the result says why.

A scene file that is not in a folder of its own name gets no manifest, because other scenes may share that folder.

The seed and the shot list are left out until something uses them. Camera, lens and engine stay in the json beside each image (0026).

## Consequences

Saving from Blender's own menu does not update the manifest, so it holds no fact that such a save makes wrong, except the Blender version. A default profile can be changed but not removed through the tools. A manifest left in the folder of a deleted scene is reused by a new project of that name.
