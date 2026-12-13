# 0058. Splits within a dataset

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [9d38ccf](https://github.com/vanessadp17/syren/commit/9d38ccfc42fb98cc99f121cd186b699090669ab9), [1bc2ea9](https://github.com/vanessadp17/syren/commit/1bc2ea96c89ccf6e85db7598cc83511a4ac572e8), [5e15245](https://github.com/vanessadp17/syren/commit/5e15245e4566044c4dd282b0a766b83e30661686), [68a784e](https://github.com/vanessadp17/syren/commit/68a784e6363f51c0f0c7323fd216e5086365d42d), [04dd914](https://github.com/vanessadp17/syren/commit/04dd91435a42c50fc58e6ef076feefca0f55f4eb)

## Context

Training tools want images divided into groups: `train` to learn from, `val` to check progress on images the model has not learned from, and sometimes `test` for a last check. YOLO expects a folder for each. A layout sees one image at a time (0046), so the group has to be known when an image is added, before the size of the dataset is.

Renders of one scene can look almost the same. When neighbouring views of one chair end up in both `train` and `val`, the model is checked on images it has nearly seen, and its score says too much.

## Decision

Splits are off unless a layout file (0057) has a `split` with names and ratios, such as `{"train": 0.8, "val": 0.2}`. The ratios add up to 1. The built-in `yolo_detect` has these two, because its `data.yaml` has to name both.

Each image goes to the split that is furthest below its ratio, counted over the images added so far. Ten images at 80 and 20 percent give 8 and 2, and the ratios hold while a dataset grows. Nothing is random, so the same renders always give the same dataset. The counts are kept in the state file of the dataset.

`render_camera(split="val")` puts an image in a split by hand, and it counts like any other. Once a list of shots can be rendered in one call, its images stay in one split unless the list says otherwise. That split is chosen once, before the first image: the one that is furthest below its ratio with the whole group counted in, so a large group does not end up in a small split early on.

A layout uses the split in a path as `{split}` and in data as `$split`. Scripts read it as `render.split`, which is None without splits.

## Consequences

A user who renders many views of one scene has to choose splits by hand until shot lists exist, and the tool text has to say so. The first images of a small dataset can all be in `train`: at 80 and 20 percent the third image is the first in `val`, so a YOLO dataset of one or two images cannot be trained on. An image cannot move to another split later; exporting the plain renders again makes a new dataset.
