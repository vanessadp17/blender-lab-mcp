# 0042. Projects in their own folders

- Status: Accepted
- Date: 2026-12-11
- Implemented: Yes
- Commits: [e1ead58](https://github.com/vanessadp17/blender-lab-mcp/commit/e1ead5868ad1a5359c674719735853f132f54ef9), [5e6b159](https://github.com/vanessadp17/blender-lab-mcp/commit/5e6b15934a57e354a4b47515ca2fffd3eb067451), [6a9ada0](https://github.com/vanessadp17/blender-lab-mcp/commit/6a9ada098d24a9250f705457ef7085beafa03104), [f82e182](https://github.com/vanessadp17/blender-lab-mcp/commit/f82e18230941ce35af674169187b9a050157c333), [4fd9bb4](https://github.com/vanessadp17/blender-lab-mcp/commit/4fd9bb4ff6d5d5d6e981bd46bce58ec9d57623e1)

## Context

A project was whatever blend file was open, and the server could not create, open or save one. Starting another scene loses the one that is open, and Blender cannot say whether there is anything to lose: `bpy.data.is_dirty` stays false after edits made through Python, which is how every tool here edits.

## Decision

A project is `<projects_dir>/<name>/<name>.blend`. `projects_dir` defaults to `Blender Lab` in the user's Documents folder, where Blender's own save dialog starts, and is changed with `blab config set projects_dir` (0041) or per project with a folder argument. Names are letters, digits, dashes, underscores and single spaces, so they are safe file names everywhere. An existing project is never replaced.

Projects are stored apart from renders, which stay in `out/<project>/` (0026). Renders can be wiped, or kept on another disk, without touching the scenes.

Before a tool replaces an open scene that holds any object, the user is asked to save it, leave it or cancel, as an office program does. The question is an MCP elicitation, so the user answers it and not the model. A client that cannot show it gets an error telling the model to ask, and passes the user's answer in `open_scene`, which is ignored when the question can be shown. Cancelling, declining or a failed save leaves everything as it was.

Parallel renders are not built yet, but they will follow these rules: one Blender edits and saves a project, and workers are headless, each on its own port, start with the file on their command line and never save. They read the file on disk, so a batch saves first.

## Consequences

The question is asked even right after a save, because a change cannot be detected. A client that claims to support questions but answers them by itself, such as a run without a user, cannot leave a scene that holds objects. Two projects with the same name in different folders share one render folder. A project folder can hold textures and Blender's backup files beside the scene.
