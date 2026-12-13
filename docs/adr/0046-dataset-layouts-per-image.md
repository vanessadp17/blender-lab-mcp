# 0046. Dataset layouts per image

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [9e4848f](https://github.com/vanessadp17/blender-lab-mcp/commit/9e4848f7d676df833ef0c4a5d9a4a16baa259d16), [e15df5a](https://github.com/vanessadp17/blender-lab-mcp/commit/e15df5a7a2d5039cd51c5dccf35b3fea66a4cdad), [b80c024](https://github.com/vanessadp17/blender-lab-mcp/commit/b80c024d1f225fcdf472a3518e575aa8b7ce65c9), [7425727](https://github.com/vanessadp17/blender-lab-mcp/commit/7425727fa0170611cc44e5d7910db3f69bf25868), [9b4c645](https://github.com/vanessadp17/blender-lab-mcp/commit/9b4c645ad0fe1ec2ad011effac82fdf07f881f3a), [5bde514](https://github.com/vanessadp17/blender-lab-mcp/commit/5bde514400de77d9c2821a19140aa3eb54eafd39), [80c7ff4](https://github.com/vanessadp17/blender-lab-mcp/commit/80c7ff418349fb55e0b265162818e0f251f542b8)

## Context

A training tool needs images, masks and labels in the folders it expects, and people differ in what that is: one folder per label, a json per image, a split. Renders are numbered files with a json each (0026) and label ids that can change between renders (0044). COCO is common, but asks for polygon or run-length segmentations, which a first version does not need.

## Decision

A layout is one function, `save(render, out) -> None`, called once for each image. `render` is plain data about that image and `out` is the folder of the dataset, which the layout fills as it likes. There is no object for the whole dataset, so the same layout works while rendering, one image at a time, and over renders that already exist. A layout that keeps a shared file adds to it.

The default layout writes `images/`, `masks/`, `object_masks/`, `labels.json` and `metadata.jsonl` with one row per image. Its `file_name` columns follow the Hugging Face ImageFolder convention. A user replaces it with a Python file that defines `save`, kept in the `layout_script` setting or given to one export. The file is loaded anew for every render, so an edit counts at once. `blab dataset test` runs a script on made-up images without Blender.

The fields of `Render` are a contract with those scripts: later versions may add fields, but do not rename or remove any. `labels` and `objects` hold only what its masks show, because a scene holds things the camera does not see. They and the mask paths are None for a render without masks.

`render_camera` takes an optional `dataset`. With it, Blender writes into a staging folder, the layout is called, and the staging folder is deleted, so nothing is stored twice. Without it the render stays a plain numbered one, because many renders only check a framing. `blab dataset export` calls the layout for each plain render of a project, into a new folder that gets a number when its name is taken.

Label ids are given per dataset, in the order the labels arrive, and never change, because images that were written before cannot be corrected. The mask is rewritten to those ids before the layout sees it. They are kept with the next image number in `<dataset>.state.json` beside the dataset, not in it, so a layout owns its whole folder. A number is used up before the layout runs, so a failed layout never leads to two images with one name.

A layout script is ordinary Python with the user's permissions. Its path comes from the user's settings or command line and never from a tool argument. What it prints goes to stderr, because stdout carries the MCP protocol.

`blab dataset index` writes `index.json`, a list of the plain renders with what is visible in each. It is rebuilt every time.

Changed by 0057 and 0058: a layout can also be a JSON file, which a tool may name and save. The state file then keeps the layout and the split counts too, and `Render` gains `split`.

## Consequences

A layout cannot see all images at once, so a split is decided per image and a single annotation file is read and rewritten each time. If a layout fails while rendering, the staging folder is kept and named in the error; if it returns without saving the image, the image is lost. Images rendered into a dataset are not in the index and cannot be exported again. Two servers must not render into one dataset at the same time, because they would share its state file. Changed by 0075: they can, one image at a time.
