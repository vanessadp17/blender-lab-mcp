# 0076. Rendering shared by every way in

- Status: Accepted
- Date: 2026-12-13
- Implemented: No
- Commits: none

## Context

Rendering an image and adding it to a dataset was written inside the MCP tool `render_camera`. A shot list (#65), `syren render` (#128) and the planned server and client (0070) need the same steps, and none of them should go through MCP. A live run (0074) gets its frames from shared memory, so it needs a dataset but never a render through this path.

## Decision

`syren.rendering` holds these steps and imports nothing from MCP. It has two functions that do not need each other:

- `render_image` renders one image into a folder, with the masks and boxes that were asked for.
- `add_image` adds a finished image to a dataset, whichever way it was made. It reads the json of the image and the files that json names.

A third function, `render_into_dataset`, calls both with a staging folder between them, as 0046 describes. The MCP tool only turns its arguments into options.

What to render is one set of words, the same that layout files use for what they need (0057): `mask`, `object_mask`, `objects`, `box`, `full_box`, `depth` and `normals`. The switches of `render_camera` are turned into that set, so a layout and a switch cannot come to mean different things.

Blender is only reached through `client.execute`. No host or port is read here, because our own add-on (0069) has neither.

## Consequences

A new way in is a thin layer over this module. Errors are plain `ValueError`s, so each way in shows them in its own manner. Whoever calls `add_image` with files of their own has to write the json of a render beside them.
