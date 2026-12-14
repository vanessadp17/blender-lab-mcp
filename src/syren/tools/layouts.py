from typing import Any

from mcp.server.fastmcp import FastMCP

from syren.dataset import layout_library
from syren.dataset.layout_writer import FIELDS

INSTRUCTIONS = """\
A layout file decides the files of a dataset: their folders, names and contents. list_layouts shows
the ones there are, such as yolo_detect for YOLO and hf_flat for Hugging Face. When none fits what
the user wants, write one of your own, most easily with extends and only what differs. Look at it
with preview_layout, show the user the files it makes, and keep it with save_layout."""


def register(server: FastMCP) -> None:
    @server.tool()
    def list_layouts() -> dict[str, Any]:
        """List the dataset layouts, built in and custom, and the fields a layout can use.

        renders is what Blender has to render for each image. A layout that cannot be used has a
        problem instead. fields are grouped by where they can be used: anywhere, in what is written
        for each image, in a loop over objects, or in a loop over labels.
        """
        fields: dict[str, dict[str, str]] = {}
        for name, spec in FIELDS.items():
            fields.setdefault(spec.scope or "anywhere", {})[name] = spec.about
        return {"layouts": layout_library.list_layouts(), "fields": fields}

    @server.tool()
    def preview_layout(layout: str | dict[str, Any]) -> dict[str, Any]:
        """Try a layout on three made-up images, without Blender and without keeping files.

        layout is the name of one, or a layout you wrote. Returns the complete layout, what Blender
        would render for each image, the files it makes and the contents of those with data. The
        images show a chair and a table, then a chair and a lamp, then nothing.

        A layout is an object with files, and optionally description, name, split and extends:
        {"extends": "yolo_detect", "name": "{project}_{#:05d}", "split": {"train": 0.8, "val": 0.2},
        "files": {"image": {"path": "images/{split}/{name}.jpg", "source": "image", "quality": 95},
        "labels": {"path": "labels/{split}/{name}.txt", "body": {"$each": "objects",
        "row": ["$object.class_index", "$object.box.cxcywh_norm"]}}}}

        Each entry of files has a path and either a source (image, mask, object_mask, depth or
        normals) or a body with data. Pixels are png or jpg, only an image can be jpg, and data is
        json, jsonl, txt or yaml. A path with {#} or {name} makes one file for each image, with
        {label} one for each label, and without them one file that all images share. Paths can
        also use {split}, {project} and {dataset}. name is the name of an image and needs {#}.

        In a body, "$field" puts in a value, see list_layouts, and "$file.image" the path of
        another entry, here image, seen from this file. {"$each": "objects", "row": ...} repeats
        the row for every object; images and labels work too, and an images loop can hold an
        objects or labels loop. A file that all images share reads values of an image inside a loop
        over images or objects. The body of txt and jsonl is one loop, with a line for each row.
        split takes names and shares that add up to 1. extends starts from another layout: objects
        are merged by key, and null removes a key.
        """
        return layout_library.preview(layout)

    @server.tool()
    def save_layout(name: str, layout: dict[str, Any], replace: bool = False) -> dict[str, Any]:
        """Keep a layout under a name, so that new datasets can use it.

        layout is written as for preview_layout, and is tried in the same way before it is saved.
        The name of a built in layout cannot be used. replace overwrites a layout of the user with
        the same name: pass it only when the user asks for that. Datasets that were started with
        the old one keep it.
        """
        return {"name": name, "path": str(layout_library.save_layout(name, layout, replace))}
