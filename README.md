# Syren

An MCP server that lets an AI build true-scale scenes in Blender and render them through virtual cameras modelled on real devices, with camera pose and lens data saved beside every image.

Status: early. The server can check its connection to Blender, run code in it, create, open and save projects, build true-size boxes and cylinders, add cameras aimed at a target with the real lens and aperture of a phone (device profiles, or your own made from a photo's EXIF), and render them to png or jpeg with a metadata file beside each image, and masks of the labelled objects. Renders can be saved as a training dataset, in the format of YOLO or Hugging Face, or a layout of your own. The phone's image look comes next.

## How it fits together

    AI client  <-- MCP over stdio -->  syren mcp serve  <-- TCP socket -->  Blender (Blender Lab add-on)

The AI talks to one MCP server. It reaches Blender through the Blender Lab add-on, which is vendored in `src/syren/vendor/blender-lab-mcp/`. Decisions and their reasons are in `docs/adr/`.

## Install

Syren needs Blender 5.3 or later and [uv](https://docs.astral.sh/uv/), which also downloads a suitable Python (3.11 to 3.14). Install both for your system, then open a new terminal.

**Windows**, in PowerShell:

    winget install --id BlenderFoundation.Blender -e
    winget install --id astral-sh.uv -e

**macOS**, with [Homebrew](https://brew.sh):

    brew install --cask blender
    brew install uv

**Linux**, where the snap is for x86-64 only:

    sudo snap install blender --classic
    curl -LsSf https://astral.sh/uv/install.sh | sh

Blender from [blender.org](https://www.blender.org/download/) works on all three. On Linux, unpack it in `/opt` or your home folder, where syren looks for it, or use the Flatpak `org.blender.Blender`.

Then, on every system, close Blender and run:

    uv tool install syren
    syren setup

If the terminal does not know `syren`, run `uv tool update-shell` and open a new one. `pip install syren` works too, but many Linux distributions and Homebrew only allow it in a virtual environment.

Setup finds Blender, installs the Blender Lab add-on into it, asks where to keep your projects and renders, offers a bookmark to your projects in Blender's file window, and offers to add syren to Claude Code. For another AI client it prints the command to register. Run it again after an upgrade, because a new version can bring a newer add-on.

The command that starts the server was `syren serve` up to version 0.5.1 and is now `syren mcp serve`. Run `syren setup` after upgrading to correct Claude Code. In another client, change the arguments to `mcp serve`.

On Windows, close your AI client before you upgrade syren, unless it starts syren through `python.exe`. A client that runs `syren.exe` locks that file. `uv tool upgrade syren` then reports an error although syren is upgraded, and `pip install --upgrade syren` leaves syren broken until you close the client and run it again. `syren setup` registers syren through `python.exe` in Claude Code, and prints that command for other clients, so run it once after upgrading.

Two things stay yours: turn on online access in Blender (Edit > Preferences > System), which the add-on needs to listen on your own computer, and then start Blender.

When something does not work, `syren doctor` checks Blender, the add-on and the connection, and prints a fix for each problem.

If Blender is not found, say where it is. The path is that of the program itself:

| System | Command |
|---|---|
| Windows | `syren config set blender_bin "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"` |
| macOS | `syren config set blender_bin /Applications/Blender.app/Contents/MacOS/Blender` |
| Linux | `syren config set blender_bin /opt/blender-5.3/blender` |

In a script, where nothing can be asked, use flags:

    syren setup --yes --register --bookmark --projects-dir D:/Scenes --out-dir D:/Renders

The commands below start with `uv run` because they are for a checkout. Leave it out when syren is installed.

## Setup from a checkout

    uv sync
    uv run pre-commit install
    uv run syren setup --no-register

Enable online access in Blender, then start Blender normally. The add-on listens on localhost:9876 and starts by itself. Headless:

    blender --background --online-mode --command blender_mcp

When `blender` is not on the path, as is usual on Windows and macOS, use the full path of the program.

## Use

    uv run syren version
    uv run syren mcp serve

`.mcp.json` registers the server for Claude Code in this folder.

Settings are kept for you in a config file. `SYREN_` environment variables, for example `SYREN_OUT_DIR`, override it:

    uv run syren config show
    uv run syren config set out_dir D:/Renders
    uv run syren config unset out_dir

Renders go to `out/` beside the config file unless `out_dir` says otherwise. `syren config show` prints both paths. The config file is in:

| System | Folder |
|---|---|
| Windows | `%LOCALAPPDATA%\syren` |
| macOS | `~/Library/Application Support/syren` |
| Linux | `~/.config/syren` |

To keep using the `out/` folder of a checkout, set `out_dir` to it.

Projects are kept apart from renders, each in its own folder with a small manifest, by default `Documents/Syren/<name>/<name>.blend`. To keep them somewhere else:

    uv run syren config set projects_dir D:/Scenes

Device profiles you make yourself are saved in `assets/camera_profiles/custom/` beside the config file, so upgrades do not touch them. The AI makes one from a photo or from values you give it, and copies a built-in phone when you want to change it. A lens can have modes for its other kinds of photo, each with what differs from the default one and where that comes from. With made-up values:

```json
"modes": {
  "48mp": {"resolution_px": [8064, 6048], "source": "my own photo"},
  "2x": {"equivalent_focal_mm": 48, "source": "the spec sheet"}
}
```

A zoom lens of a camera has a `range` in place of `focal_length_mm` and `f_number`, with the widest f-number at each focal length, and needs `sensor_width_mm`:

```json
"range": [{"focal_length_mm": 24, "f_number": 2.8}, {"focal_length_mm": 70, "f_number": 4}],
"sensor_width_mm": 36
```

To zoom like the phone, give each lens or mode the zoom at which the phone changes to it, as `zoom_from`, and give the profile its highest zoom, as `max_zoom`. Between two of them the image is zoomed digitally: with a `tele` from 5, a zoom of 7 is that lens and 1.4x digital. The built-in phones have no zoom values yet. With made-up values:

```json
"max_zoom": 25,
"lenses": {
  "ultrawide": {"zoom_from": 0.5, "...": "..."},
  "main": {"zoom_from": 1, "...": "...", "modes": {"2x": {"zoom_from": 2, "...": "..."}}},
  "tele": {"zoom_from": 5, "...": "..."}
}
```

## Cameras

Ask the AI for a camera in your own words. It calls `create_camera`, `edit_camera`, `render_shots` or `orbit_shots`, and each of them takes `optics` and `aim` in one of these forms:

| `optics` | Meaning |
|---|---|
| `{"profile": "iphone_15_pro", "lens": "tele"}` | a lens of a device profile, `main` when `lens` is left out |
| `{"profile": "my_phone", "lens": "main", "mode": "48mp"}` | a mode of that lens, the default photo when `mode` is left out |
| `{"profile": "my_phone", "zoom": 7}` | the lens and mode the phone uses at that zoom, and the rest digital |
| `{"profile": "iphone_15_pro", "resolution_px": [1008, 756]}` | the same view as a small preview |
| `{"profile": "my_camera", "focal_length_mm": 50}` | a lens with a range, zoomed to 50 mm, and its wide end when `focal_length_mm` is left out |
| `{"focal_length_mm": 50}` | own values: a full frame camera when it is new, and on an existing camera only the focal length changes, which zooms a lens with a range |

| `aim` | Meaning |
|---|---|
| `{"target_name": "table", "frame_offset_pct": [70, 50]}` | an object, placed in the image as a percent of the half frame, or centred without the offset |
| `{"look_at_mm": [0, 0, 500]}` | a point, with the same optional offset |
| `{"frame_offset_pct": [20, 10]}` | the target it already has, at another place in the image |
| `{"rotation_deg": [90, 0, 45]}` | no target, only angles |

The last two need an existing camera, so `create_camera` and `orbit_shots` do not take them. A camera with another focal length or sensor width than its profile lens can have is no longer called by that name in the json.

A zoom lens may let in less light at its long end. Between two points of its range with different f-numbers, give `f_number` too.

`portrait=true` holds the phone upright, so 4032 x 3024 becomes 3024 x 4032. `crop` then cuts the image to a shape such as `{"aspect_ratio": [16, 9]}`, or to a size in pixels.

A phone that uses part of its sensor, such as a `2x` mode, has fewer pixels there than its photo has, and enlarges them. Syren does the same: it renders the pixels that part has and enlarges the image, masks, depth and normals to the size of the photo. The part gets its pixels from the sharpest mode of the lens that uses the full width, so a lens with a `48mp` mode keeps more detail at 2x. The json holds both sizes, as `resolution_px` and `rendered_px`. A crop or a small preview is not enlarged.

A video mode, such as `video_4k30`, gives still images with the view of a phone's video, which often uses less of the sensor than a photo. The built-in phones have none yet, because it has to be measured with the real phone: see [how to measure a video mode](docs/video_modes.md).

## Datasets

Give objects a label, then ask the AI to render into a dataset by name. Each image is added to `<out_dir>/<project>/<dataset>/`:

    images/shop_chairs_img_1.png
    masks/shop_chairs_img_1.png          the label id of each pixel, 0 is background
    object_masks/shop_chairs_img_1.png   the object id of each pixel, 16-bit
    depth/shop_chairs_img_1.png          the distance of each pixel, if asked for
    normals/shop_chairs_img_1.png        the direction of each surface, if asked for
    labels.json                          every label and its id
    metadata.jsonl                       one row per image: files, visible labels and objects, camera

Renders made without a dataset name are numbered files in `<out_dir>/<project>/`. They can be listed, or saved as a dataset later. A name that is taken gets a number, as in `chairs_1`:

    uv run syren dataset index shop
    uv run syren dataset export shop
    uv run syren dataset export shop --name chairs

### Depth, normals and boxes

Ask the AI for depth, normals or boxes with a render when you need them. They are off by default.

- Depth is 16-bit grey in steps of 0.5 mm, measured along the viewing direction of the camera. Multiply a pixel by `depth_unit_mm` from the metadata to get millimetres. 0 means no surface, or one farther than 32.77 m.
- Normals are 8-bit colour, relative to the camera: red is right, green is up, blue is towards the camera. `value / 127.5 - 1` gives the direction back. Mid grey means no surface.
- Boxes are added to each labelled object as `[left, top, right, bottom]` in pixels. `box_px` is around the pixels you can see, and null when there are none. `full_box_px` is around the whole object, also where it is hidden or outside the image, and null when part of it is level with or behind the camera.

A box goes around an object and its parts without a label. Parts with their own label have their own box; join them through `parent_id` to get the whole.

### Layouts

A layout decides the folders, names and contents of the files. Two come with syren:

| Layout | Makes |
|---|---|
| `yolo_detect` | images and label files per split, and the `data.yaml` to train YOLO with |
| `hf_flat` | images beside a `metadata.jsonl`, as `load_dataset("imagefolder")` of Hugging Face reads them |

Ask the AI for one by name when you start a dataset, or describe what you need: it can write a layout, show you the files it makes and save it. A dataset keeps the layout it was started with. Blender renders only what the layout uses. Pick one for all new datasets, or save plain renders with one:

    uv run syren config set layout yolo_detect
    uv run syren dataset export shop --layout yolo_detect

Layouts that divide the images into splits, such as 80 % `train` and 20 % `val`, do so as images are added. The first image in `val` is the third, so a dataset needs at least three to train on. Views that look almost the same should be in one split: ask the AI to put them all in `train` or all in `val`.

### Your own layout file

Your own layouts are JSON files in `dataset_layouts/` beside the config file. This one changes the names and shares of `yolo_detect`:

```json
{
  "extends": "yolo_detect",
  "description": "YOLO with numbered files",
  "name": "{project}_{#:05d}",
  "split": {"train": 0.7, "val": 0.2, "test": 0.1}
}
```

List the layouts, then try one by name or file on three made-up images. It shows the files, what is in them and what Blender has to render:

    uv run syren dataset layouts
    uv run syren dataset test my_layout.json

`src/syren/dataset_layouts/` has the built-in ones to learn from, and [ADR 0057](docs/adr/0057-dataset-layouts-as-files.md) explains the format.

### Your own layout script

For what a layout file cannot do, write a Python file with a function called `save`. It is called once per image, instead of the default layout, with everything known about the image and the folder of the dataset. This one makes a folder per label, each with its own `metadata.json`:

```python
import json
import shutil


def save(render, out):
    for label in render.labels or {}:
        folder = out / label
        for sub in ("images", "masks/labels", "masks/objects"):
            (folder / sub).mkdir(parents=True, exist_ok=True)

        shutil.copy(render.image, folder / "images" / f"{render.name}{render.image.suffix}")
        shutil.copy(render.mask, folder / "masks/labels" / f"{render.name}_mask.png")
        shutil.copy(render.object_mask, folder / "masks/objects" / f"{render.name}_objects.png")

        path = folder / "metadata.json"
        rows = json.loads(path.read_text()) if path.exists() else []
        rows.append({"image": render.name, "labels": render.labels, "camera": render.camera})
        path.write_text(json.dumps(rows, indent=2))
```

Try it on three made-up images, then use it for every dataset or for one export:

    uv run syren dataset test my_layout.py
    uv run syren config set layout_script D:/my_layout.py
    uv run syren dataset export shop --script my_layout.py

`layout` and `layout_script` cannot both be set for new datasets; `syren config unset` clears one.

| Field of `render` | Holds |
|---|---|
| `project`, `dataset` | their names |
| `number`, `name` | 1, 2, 3 and the default file name, `shop_chairs_img_1` |
| `image`, `mask`, `object_mask` | paths of the files to copy |
| `labels` | labels visible in this image with their ids, `{"chair": 1}` |
| `objects` | objects visible in this image: `id`, `name`, `label`, `parent_id`, and `box_px` and `full_box_px` if asked for |
| `camera`, `target` | pose, lens, resolution, the size it was rendered at and intrinsics, the full frame, whether it is upright, and its crop, and what the camera was aimed at |
| `all_labels` | every label in the dataset so far with its id |
| `depth`, `normals` | paths of the files to copy, `None` if not asked for |
| `depth_unit_mm` | millimetres per step of depth, 0.5 |
| `split` | `None`, only layout files have splits |

`mask` and `object_mask` are `None` for an image without masks. `labels` and `objects` are then `None` too, unless it was rendered with `boxes`. Copy files, do not move them: an export reads your original renders. While rendering, an image your function does not save is lost. A script runs with your permissions, so only use one you trust. To keep the default files and add to them, call `default_layout(render, out)` from `syren.dataset` in your function.

## Directories

- `src/syren/assets/` files shipped with the package; `camera_profiles/` holds the built-in device profiles
- `<out_dir>/<project>/` renders and metadata as `0001.png` and `0001.json`, with `0001_mask.png` (label ids) and `0001_objects.png` (object ids) when objects have labels and masks are not turned off, and `0001_depth.png` and `0001_normals.png` when asked for; outside the repository by default
- `src/syren/` the package
- `scripts/` repository tooling (conventions, text hygiene, ADRs, releases)
- `tests/` unit, bpy, integration and live tiers

## Tests

    uv run pytest                      # unit, plus bpy and integration when available
    uv run pytest -m unit              # fast loop
    uv sync --group bpy                # install the bpy module for the bpy tier
    uv run pytest -m live              # needs a running GUI Blender

Contributing rules are in CONTRIBUTING.md.

## Licence

GPL-3.0-or-later, see [LICENSE](https://github.com/vanessadp17/syren/blob/dev/LICENSE). The Blender Lab add-on in `src/syren/vendor/` is by its own authors, under the same licence.
