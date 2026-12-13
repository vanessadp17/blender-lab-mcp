# 0056. Render only what is asked for

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [df47c03](https://github.com/vanessadp17/syren/commit/df47c0340b6a52e014e832748a9722b78aba2de4), [4fed136](https://github.com/vanessadp17/syren/commit/4fed136e008289edef15d122288718ee2d8feaca), [f315259](https://github.com/vanessadp17/syren/commit/f31525986d5fbdfc99a7955b438010e66d6fe7cc), [044e3d4](https://github.com/vanessadp17/syren/commit/044e3d427bc614d42bdbdd74784ecf1cce679d82), [04dd914](https://github.com/vanessadp17/syren/commit/04dd91435a42c50fc58e6ef076feefca0f55f4eb)

## Context

Depth, normals and boxes are made on request (0049), but a scene with labels always gets two masks (0044), each a render of its own. A dataset of boxes needs the object mask only, and a render that checks a framing needs neither. At 4K these extra renders add up over a whole dataset.

The label mask holds nothing that the object mask does not: the json gives the label of every object, so the label of a pixel follows from its object.

## Decision

Blender renders the object mask only. The server makes the label mask from it by looking up the label of each object id, and writes the same `NNNN_mask.png` as before. The lookup is done by Pillow and took about 30 ms on a 4K mask.

`render_camera` gets a `masks` switch beside `depth`, `normals` and `boxes`. It is on by default, so a plain render keeps the files it has now.

The visible boxes can only be read from the object mask. With `boxes` on and `masks` off, the object mask is rendered, the boxes are read from it and the file is deleted, so each switch decides only what is kept. An object with a visible box then counts as visible in a dataset. With both off nothing tells what is visible, and a dataset gets no labels and objects for that image.

A dataset with a layout file (0057) does not use these switches. The layout says which files and fields it writes, and only what those need is rendered. A layout that uses boxes but no masks gets an object mask to read them from, which is not saved.

## Consequences

Every image of a labelled scene takes one render less. A dataset without depth, normals or masks costs no more than it uses. The label mask is now made outside Blender, so code that calls the blender-side function directly gets only the object mask and has to add the other. Data that was not asked for cannot be added to a dataset later without rendering again.
