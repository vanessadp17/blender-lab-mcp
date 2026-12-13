# 0076. Rendering shared by every way in

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [ae08004](https://github.com/vanessadp17/syren/commit/ae080046e993b65b25b53301273b7003c8133f02), [04dd914](https://github.com/vanessadp17/syren/commit/04dd91435a42c50fc58e6ef076feefca0f55f4eb)

## Context

Rendering an image and adding it to a dataset was written inside the MCP tool `render_camera`. A shot list (#65), `syren render` (#128) and the planned server and client (0070) need the same steps, and none of them should go through MCP. A live run (0074) gets its frames from shared memory, so it needs a dataset but never a render through this path.

## Decision

`syren.rendering` holds these steps and imports nothing from MCP. It has two functions that do not need each other:

- `render_image` renders one image into a folder, with the masks and boxes that were asked for.
- `add_image` adds a finished image to a dataset, whichever way it was made. It reads the json of the image and the files that json names.

Two more put them together. `open_dataset` asks Blender which project is open, finds the layout of the dataset (0057) and checks the split (0058), all before anything is rendered. `render_into_dataset` then renders into a staging folder and adds the image, as 0046 describes. The MCP tool only turns its arguments into options. A list of shots opens its dataset once and renders into it many times.

Other clients can open another project while an image renders. The image then belongs to a scene that was not asked for, so it is not added. The error names both projects and the render stays in its staging folder.

What to render is one set of words, the same that layout files use for what they need (0057): `mask`, `object_mask`, `objects`, `box`, `full_box`, `depth` and `normals`. The switches of `render_camera` are turned into that set, so a layout and a switch cannot come to mean different things.

With a layout file, Blender always renders png and the layout converts it to what it saves. `render_camera` refuses `format`, `quality`, `masks`, `depth`, `normals` and `boxes` for such a dataset: ignoring them would leave the user with other files than they asked for.

A layout that uses objects can meet a scene without labels. The image is added with a warning and not refused, because an image of an empty scene is useful in training.

Having both a `layout` and a `layout_script` setting stops a new dataset that names no layout, and nothing else. The server still starts, `syren config unset` can clear one of them, and started datasets go on.

Blender is only reached through `client.execute`. No host or port is read here, because our own add-on (0069) has neither.

## Consequences

A new way in is a thin layer over this module. Errors are plain `ValueError`s, so each way in shows them in its own manner. Whoever calls `add_image` with files of their own has to write the json of a render beside them.
