# 0057. Dataset layouts as files

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [9d38ccf](https://github.com/vanessadp17/syren/commit/9d38ccfc42fb98cc99f121cd186b699090669ab9), [1bc2ea9](https://github.com/vanessadp17/syren/commit/1bc2ea96c89ccf6e85db7598cc83511a4ac572e8), [f583665](https://github.com/vanessadp17/syren/commit/f5836659098fdef4b17ead56f2916fdf0704a1cf), [5e15245](https://github.com/vanessadp17/syren/commit/5e15245e4566044c4dd282b0a766b83e30661686), [04dd914](https://github.com/vanessadp17/syren/commit/04dd91435a42c50fc58e6ef076feefca0f55f4eb), [157c932](https://github.com/vanessadp17/syren/commit/157c9329d5c3ec77dd33d72610592f45c4653ba7), [6e14d8f](https://github.com/vanessadp17/syren/commit/6e14d8f0cbf365a2fa79aca52ebf501642f33133)

## Context

A dataset has the default layout or one written as a Python script (0046). A script can do anything, so its path may never come from an AI, which means an AI cannot adapt a dataset to what the user asks for. A user who only wants other names or folders has to write Python too. Name templates (0047) and built-in layouts by name (0048) would each solve a part of this, with a setting and a table of functions of their own.

## Decision

A layout can be a JSON file that lists the files of a dataset. It is data and never runs code, so MCP tools may read, try and save one. It replaces 0047 and 0048. Scripts stay for what a file cannot say, and the default layout does not change.

```json
{
  "extends": "yolo_detect",
  "name": "{project}_{#:05d}",
  "split": {"train": 0.8, "val": 0.2},
  "files": {
    "image": {"path": "images/{split}/{name}.jpg", "source": "image", "quality": 95},
    "labels": {
      "path": "labels/{split}/{name}.txt",
      "body": {"$each": "objects", "row": ["$object.class_index", "$object.box.cxcywh_norm"]}
    }
  }
}
```

**Files.** Each entry has a path and either a `source`, which is the image, a mask, depth or normals, or a `body` with data. Only what is listed is saved, and only what the entries need is rendered (0056).

**Paths.** The path decides how many files there are. With `{#}` or `{name}` there is one per image, with `{label}` one per visible label, and without them all images share one file. `{split}` (0058), `{project}` and `{dataset}` can be used too. `{#}` is the image number and takes a width, as in `{#:05d}`. `name` must contain it, or images would overwrite each other.

**Extensions.** The extension picks the encoder: png and jpg for pixels, and json, jsonl, txt and yaml for data. Masks, depth and normals can only be png, because jpg changes their values. Yaml is written as json, which every yaml reader accepts, so no library is needed. A new file type is one encoder and one row in a table, as in `formats.py`.

**Bodies.** `"$field"` puts in a value, and `$each` repeats a row for every image, object or label. An `images` loop can hold an `objects` or a `labels` loop, and loops go no deeper. A shared file can use the values of an image only in a loop over images or objects. An unknown value is null in json and `nan` in txt, where leaving it out would shift the columns. There are no expressions and no conditions: once a layout needs logic, a script is easier to read and test. Fields are a table of a name, a function and the data it needs, so new measurements are added in one place.

**Shared files.** A shared jsonl or txt file is added to. A shared json file is read, extended and replaced in one step: lists of images and objects grow, and everything else is written anew. A list of labels always holds every label of the dataset. An export does this once at the end and not for each image.

**Extending.** `extends` starts from another layout. Objects are merged by key and null removes a key, as in a JSON merge patch, so a small change stays small.

**Where they are.** Built-in layouts ship in `dataset_layouts/` in the package, and the user's own are in `dataset_layouts/` beside `config.json`. They are not assets: those go into a scene, while a layout says how the output is saved, and `assets_dir` may point to a library of models shared by many. The rules for names are those of device profiles (0051): a new layout cannot take the name of a built-in one, and a user's layout stays in use when a later version adds one with its name. The first two are `hf_flat`, images beside a `metadata.jsonl` as Hugging Face reads them, and `yolo_detect`. `hf_flat` writes label names as `categories`, because nothing else in it explains a number. An image without objects gets an empty label file in `yolo_detect`. Formats that have something to settle, such as the outlines of COCO, get their own ADR.

**Choosing one.** A new dataset takes the layout named in the call, then the `layout` or `layout_script` setting, then the default. Having both settings is an error. The complete layout is kept in the state file of the dataset, which uses that copy from then on. Asking for another layout is an error before anything is rendered.

**Checks.** A layout can come from an AI, so it is treated as untrusted. Paths must be relative and stay inside the dataset, placeholders cannot reach into Python objects, and characters that are unsafe in file names are replaced in labels and project names. Two entries that write one path, or two labels that become one folder name, are an error. A layout is tried on made-up images before it is saved.

An export stops and names the renders that lack something the layout uses, such as depth or masks (0056). Without masks an image would look as if nothing is in it, which teaches a model something false. Visible boxes in the json are enough for a layout that needs no mask file.

Changed by 0082: the built-in layouts move to `builtin/dataset_layouts/` in the package.

## Consequences

Most datasets need no Python, and a new format is usually one JSON file. The format of layout files is a contract: later versions may add to it but not change what a file means. Editing a layout does not change datasets that already use it. A single render into a dataset with a shared json file rewrites that file, which gets slower as it grows; exporting plain renders avoids that. Before rendering into a dataset the server asks Blender which project is open, one more short call.

The `yolo_detect` layout writes no `path` in `data.yaml`. Ultralytics then starts from the folder of that file, while `.` would mean the folder a training was started from.
