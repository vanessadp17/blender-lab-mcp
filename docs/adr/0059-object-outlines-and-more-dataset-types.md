# 0059. Object outlines and more dataset types

- Status: Accepted
- Date: 2026-12-12
- Implemented: Partial
- Commits: [4b0206a](https://github.com/vanessadp17/syren/commit/4b0206af1ec2ae8e997a511cec9b41294ac986ab)

## Context

Layout files (0057) start with `hf_flat` and `yolo_detect`, which need boxes only. COCO and YOLO segmentation also want the outline of each object, and Pascal VOC wants xml and counts pixels in its own way. The object mask (0044) has the exact pixels, but an outline has to be made from it. The usual tools for that, OpenCV and numpy, are large dependencies.

An outline as a list of points cannot hold a hole, and YOLO takes one list per object, also when a pole in front cuts the object in two. Many tools keep the outer outline only, which fills the gaps of a chair.

## Decision

**Tracing.** Outlines are traced along the edges of the visible pixels, with Pillow and the standard library, and simplified to within one pixel. In a trial on a 4K mask this took about 10 to 30 ms for each object, and an outline of 4544 points kept 494 of them and matched 99.9 percent of the mask. The same module finds areas and visible boxes.

**Visible boxes.** Scanning the mask once for each object, as first planned, was slower than the code it replaces from about 60 to 100 objects and took 5 s for 1000. Instead Pillow marks each pixel whose id differs from the one on its left, and only the runs between marks are read. On 4K masks this is 3 to 5 times as fast as before up to 300 objects, twice as fast at 1000 and 1.3 times at 5000.

A mask with more than one mark for each 16 pixels, such as labelled grass, has too many runs. There every row is read as before, which costs 60 to 80 ms more than it did, for the marks. Reading the runs instead took up to 2 s on grass and 11 s on noise.

**Holes and parts.** A hole is connected to its outline by a bridge that is walked in both directions, so it covers no area. COCO gets one polygon for each separate part. YOLO gets a single one, with the parts connected in the same way. On a mask of a chair with two gaps, pycocotools read such a polygon back exactly, while the outer outline alone matched 32 percent. The fill of OpenCV also paints the pixels on the line and matched 98 percent.

Run-length encoding is left out. It is exact too, but many COCO tools expect polygons.

**COCO.** `coco` writes one file of annotations for each split. The id of an annotation is the image number times 32768 plus the object id, which is at most 32767 (0044). It needs no counter and is never 0, which the COCO evaluation reads as no match. When a label is new, the label lists in the files of all splits are written again, or a label first seen in `train` would be missing from `val`.

**YOLO segmentation.** `yolo_segment` extends `yolo_detect` and changes only the rows of the label files.

**Pascal VOC.** `voc` writes one xml file for each image and a list of images for each split. Its pixels count from 1 and its boxes include the last pixel, so `xmin` and `ymin` are one more than ours and `xmax` and `ymax` are the same. The devkit page could not be reached; this is what Detectron2 assumes when it reads VOC. `truncated` is 1 when the full box (0049) reaches outside the image or is not known.

**File types.** xml is for files of one image. Its body has one root, and a list repeats its element. csv takes the keys of a row as its header. An unknown value is left out in xml, empty in csv and `nan` in txt, where a missing one would shift the columns.

## Consequences

No dependency is added. Outlines show what is visible, like `box_px`, so a hidden part is not outlined. A tool that draws the polygon shows the bridges as thin lines. A tool that paints the pixels on the line adds about a pixel around an object, which matters for very small parts. An object seen as a hundred specks, such as a plant, takes noticeably longer to connect. COCO ids pass the range of 32 bits after about 65000 images.
