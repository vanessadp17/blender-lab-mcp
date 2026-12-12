# 0044. Label and object masks

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [ea45b1a](https://github.com/vanessadp17/blender-lab-mcp/commit/ea45b1a9f0a396b97ca8bebd62764fb32ea4861e), [dae9d07](https://github.com/vanessadp17/blender-lab-mcp/commit/dae9d07b618b706efb6644fc4190b4d7bd972412), [eb737bb](https://github.com/vanessadp17/blender-lab-mcp/commit/eb737bb50b364857e3b032186639aff08253ddef), [d0200ce](https://github.com/vanessadp17/blender-lab-mcp/commit/d0200cecd3a12b6ee11a0b189e7a9604770e19e6)

## Context

Objects carry a label (0024), but nothing says which pixels of a render belong to which label. A dataset needs that exactly, for parts and for wholes, and needs to tell two objects with the same label apart so they can be counted or followed across images. Blender offers Cryptomatte and the object index pass. Cryptomatte keeps soft edges and knows whole assets, but needs multilayer EXR files and decoding of hashed names before a training tool can use it. The object index pass holds one number per pixel and fits in an ordinary PNG.

## Decision

A render of a scene with labels writes two masks beside the image: `NNNN_mask.png`, 8-bit grey, holds the id of the label, and `NNNN_objects.png`, 16-bit grey, holds the id of the object. Zero is background or an object without a label. The json names both files, maps every label in the scene to its id and lists the labelled objects with their id, name, label and parent.

Ids start at 1, over the sorted labels and the sorted object names, so the same scene always gives the same ids. Adding a label can change them in later renders, so the json beside each image is what gives them meaning. An object without a label belongs to its nearest labelled ancestor, so an unlabelled leg does not leave a hole in its table. `parent_id` is the nearest labelled ancestor of a labelled object, so a whole is an object and its descendants.

Each mask is its own render of a copy of the scene, with the object index pass written through the compositor without any colour transform. It always uses Cycles on the CPU with one sample at the centre of each pixel, no denoising and no depth of field, whatever engine made the image. More samples, denoising or a lens blur would mix ids into numbers that belong to nothing. The copy keeps the open scene unchanged; only pass indices and the camera's depth of field are shared with it, and they are put back.

There can be 255 labels and 32767 objects, the limits of an 8-bit image and of Blender's pass index. More is an error before anything is rendered. A scene without labels writes no masks, and the json says null.

Changed by 0056: Blender renders only the object mask, the label mask is made from it, and both can be left out.

## Consequences

Mask edges are hard and stay sharp where the image is out of focus. Two quick renders are added to each image of a labelled scene. Only the first view layer is masked, and objects that are only present through a collection instance count as background. The compositor property of the scene is marked for removal in Blender 6.0, so this has to be revisited when the pinned version moves.
