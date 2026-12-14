# 0084. Render numbers reserved by their json

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [b73e674](https://github.com/vanessadp17/syren/commit/b73e6749bf86b37ea2052f4fc6616463fe4951fe), [91e0d7d](https://github.com/vanessadp17/syren/commit/91e0d7d79efbc3d6a55d93ab7736470f0e67c242), [9735ecc](https://github.com/vanessadp17/syren/commit/9735ecc7741cb8abca1605bbd505534caeb17cfe)

## Context

0026 numbers a plain render as the highest number in `out/<project>/` plus one, and says that files are never overwritten. Nothing makes that true. The number is only seen by others once files land: the image after the render and the json at the end. Two Blenders that render into one project at the same time can therefore take the same number, and Blender writes over the other's files without a word. One Blender never does this, because it runs one request at a time, but a headless Blender beside the open one, `syren render` (#128) and later workers can.

0026 also left open what a number covers, what a failed render leaves behind, who may write the json, and what a reader of the folder sees while a render runs. Its sentence about the number is replaced here. The rest of 0026 stands.

## Decision

A number stands for every file whose name is that number, alone or followed by `_` and a kind: the image, its json, `_objects.png` (0044), `_depth.png` and `_normals.png` (0049) and `_mask.png` (0056).

Blender reserves the number before it renders. It takes the highest number in the folder plus one and creates `NNNN.json` empty with exclusive create, which only one process can do. When that file exists already, another render has the number, and it tries the next one. The empty json holds the number for the whole render. It is a file and not a lock, so it needs no library in Blender, and a reader of the folder sees it.

The json is written once Blender has rendered everything, over the empty one. Before the call returns, the server may add to it, as 0056 does with the visible boxes. Nothing else writes it.

When a render fails in Blender after the reservation, Blender removes every file of its number, the empty json included, and the number is free again. When the server stops waiting after `render_timeout`, Blender still finishes and writes its files. When Blender crashes, the empty json stays: the number stays used, and the folder has a gap.

A reader of the folder, such as the index of plain renders and the export, skips an empty json and reports its number as skipped, because it is a render that is still running or one that never finished.

Numbers are taken again after the highest one is deleted, as before. A counter that only grows would avoid that, but it would be one file that every render rewrites, which 0026 ruled out.

## Consequences

Two renders into one project never share a number, also from different Blenders, as long as the folder is on a disk with a working exclusive create. On a network drive that is only as good as the drive, as for the dataset lock (0075). A crash leaves an empty json behind that the user may delete. Anything that refers to a plain render by its number can point to another image once the highest one is deleted and rendered again. Numbers keep four digits and sort by name only up to 9999. Datasets are not affected, because each render goes to a staging folder of its own and is added under the dataset lock (0075). Two projects with the same name still share a folder (#193).
