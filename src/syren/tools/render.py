from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from syren.bridge.client import BlenderClient
from syren.config import Settings
from syren.formats import ImageFormat
from syren.rendering import (
    BOXES,
    MASKS,
    RenderOptions,
    open_dataset,
    render_image,
    render_into_dataset,
)
from syren.tools import Px

INSTRUCTIONS = """\
render_camera renders through a camera and saves the image under out/<project>/ as a numbered
file with a json of the camera pose, optics and aim beside it. Pick the image format, the engine
and the device; cycles on the cpu is the default. When objects have labels it also saves two masks,
NNNN_mask.png with the label of each pixel and NNNN_objects.png with the object, and the json maps
their ids to names. Pass masks=False to leave them out, such as while you check framing and light.

To build a training dataset, label the objects first, then pass the same dataset name to every
render_camera call that belongs in it. Leave dataset out while you check framing and light, so
test renders stay out of it.

A dataset can have a layout, which decides the files it has and what is rendered for them. Name it
with the first image, as in layout="yolo_detect", and the dataset keeps it. With a layout, leave
out format, quality, masks, depth, normals and boxes. Some layouts divide the images into splits
such as train and val. That happens by itself, but views that look almost the same must be in one
split, or the model is checked on images it has nearly seen: pass the same split for all of them,
and another split for other scenes or arrangements.

depth, normals and boxes add more ground truth to a render: the distance of each pixel, the
direction of each surface, and where each labelled object is in the image. Ask for them when the
user wants them, and then for every image of that dataset."""


def register(server: FastMCP, client: BlenderClient, settings: Settings) -> None:
    @server.tool()
    def render_camera(
        camera_name: str | None = None,
        format: ImageFormat | None = None,
        engine: Literal["cycles", "eevee", "workbench"] = "cycles",
        samples: Px = 64,
        device: Literal["cpu", "gpu"] = "cpu",
        quality: int | None = None,
        dataset: str | None = None,
        masks: bool = True,
        depth: bool = False,
        normals: bool = False,
        boxes: bool = False,
        layout: str | None = None,
        split: str | None = None,
    ) -> dict[str, Any]:
        """Render through a camera and save the image with its metadata under out/<project>/.

        Renders the scene camera unless camera_name is given. The image is numbered 0001, 0002 and
        so on, with a json of the same number holding the camera pose in millimetres, its optics,
        pixel intrinsics and the aim. quality (1 to 100) applies to jpeg only. samples applies to
        cycles and eevee, and device to cycles. Blender must run on this machine.

        When the scene has labelled objects, two masks of the same size are saved beside the image:
        mask_path is 8-bit grey with the label id of each pixel, object_mask_path is 16-bit grey
        with the object id, and 0 is background in both. The json holds labels as {label: id} and
        objects with their id, name, label and parent_id. Both paths are null without labels
        or with masks=False, and masks cannot be added later without rendering again.

        depth saves depth_path, 16-bit grey: the pixel value times depth_unit_mm in the json is
        the distance along the viewing direction, and 0 is no surface or farther than 32.77 m.
        normals saves normals_path, 8-bit colour: red is right, green is up and blue is towards
        the camera, stored as (n + 1) / 2. boxes adds two boxes to each labelled object in the
        json as [left, top, right, bottom] in pixels: box_px around the pixels you can see, null
        when there are none, and full_box_px around the whole object, also where it is hidden or
        outside the image. depth and normals work without labels and add one quick render each. The
        masks share one, which boxes need too: with masks=False they still cost it, but no mask
        is kept.

        With dataset, the image is added to out/<project>/<dataset>/ instead and no numbered files
        are written. A layout file, or the user's layout script, decides the files there. Without
        one the image is images/<name>.png or .jpg under dataset_path, with its masks in masks/ and
        object_masks/, depth/ and normals/ if asked for, and a row in metadata.jsonl. labels lists
        what is visible, or is null without labels or when both masks and boxes are off.

        layout names the layout file of a new dataset; without it the user's setting is used. A
        dataset keeps the layout it was started with. The layout decides the image format and what
        is rendered, so format, quality, masks, depth, normals and boxes cannot be given with one.
        split puts the image in that split of the layout, such as train or val; without it the one
        furthest below its share is taken.
        """
        needs = {
            *(MASKS if masks else ()),
            *(BOXES if boxes else ()),
            *(("depth",) if depth else ()),
            *(("normals",) if normals else ()),
        }
        options = RenderOptions(
            camera_name=camera_name,
            format=format or ImageFormat.PNG,
            quality=quality,
            engine=engine,
            samples=samples,
            device=device,
            needs=frozenset(needs),
        )
        if dataset is None:
            if layout is not None or split is not None:
                raise ValueError("layout and split need a dataset")
            return render_image(client, settings.out_dir, options, settings.render_timeout)
        opened = open_dataset(client, settings, dataset, layout, split)
        changed = {
            "format": format is not None,
            "quality": quality is not None,
            "masks": not masks,
            "depth": depth,
            "normals": normals,
            "boxes": boxes,
        }
        if opened.rules.layout is not None and any(changed.values()):
            raise ValueError(
                f"the layout {opened.rules.layout.name} decides what is rendered and saved, "
                f"so leave out {', '.join(key for key, given in changed.items() if given)}"
            )
        return render_into_dataset(client, opened, options, settings.render_timeout, split)
