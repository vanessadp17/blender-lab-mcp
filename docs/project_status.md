# Project status

Last updated 2026-12-13, at v0.5.1. Planned work lives in [GitHub issues](https://github.com/vanessadp17/syren/issues) and on the [project board](https://github.com/users/vanessadp17/projects/2); this page summarises and links them. How to pick up work is in [CONTRIBUTING](../CONTRIBUTING.md#picking-up-work).

Goal: an AI builds true-scale scenes in Blender and renders them through virtual cameras modelled on real phones, with pose and lens data saved beside every image, so the output can become a labelled dataset.

## Current surface

**MCP tools (official `mcp` SDK, stdio)**

| Tool | Purpose |
|---|---|
| `ping` | server version and the assets and output directories |
| `blender_status` | connection check, Blender version, scene units |
| `execute_blender_code` | run arbitrary Python in Blender, returns `result`, stdout, stderr; `changes_scene` says whether the code changes the file |
| `new_project` | empty project in its own folder, asks before leaving the open scene |
| `open_project` | project by name or any `.blend` by path, scripts in the file do not run; `origin` says whether syren created or edited the file |
| `save_project` | save in place or under a new name, never over another project |
| `list_objects` | every object with its type, parent and label |
| `get_object` | size in mm, world location and rotation, parent and label of one object |
| `list_cameras` | every camera with its optics, pose, profile and aim |
| `create_object` | box, cylinder, sphere or plane in mm, with `parent_name` and `label`, size read back |
| `import_model` | obj, gltf or glb from `assets/models/` at true size, checked against `expected_size_mm` |
| `move_object`, `rotate_object` | set the world location in mm or the world rotation in degrees |
| `delete_object` | one object, or its children too with `with_children` |
| `clear_scene` | remove every object and keep the scene settings |
| `set_material` | a base colour, or a texture from `assets/textures/` with a real repeat size in mm |
| `add_light` | point, area or sun light with real power, aimed at an object or point |
| `create_camera` | `optics` from a profile, a phone's zoom or typed values, `aim` at an object or point with `frame_offset_pct`, `portrait`, `crop`, `f_number`, `focus_mm` |
| `render_camera` | png or jpeg, cycles, eevee or workbench, cpu or gpu, writes image and json, and label and object masks of labelled objects; `masks=False` leaves the masks out; `depth`, `normals` and `boxes` on request; with `dataset` it saves through the dataset layout, and `layout` and `split` choose them |
| `list_layouts`, `preview_layout`, `save_layout` | the dataset layouts with their fields, a trial on made-up images, and a layout of your own |
| `list_profiles` | built-in and custom device profiles with their lenses, modes and zoom |
| `profile_from_photo` | custom lens, or a photo mode of one, from a jpeg's EXIF |
| `save_profile`, `save_mode` | custom lens, or a photo mode of one, from typed values, with the zoom it starts at |
| `copy_profile` | a profile of your own from any other, to extend a built-in phone |

**Server instructions:** one prompt text sent to the AI client describing units, tools and profiles.

**CLI (`syren`):** `setup`, `doctor`, `mcp serve`, `version`, `config set`, `unset`, `show` and `dataset index`, `layouts`, `export`, `test`. No command runs a render or a scene without an AI client.

**Configuration:** a user config file (ADR 0041), with `out/` beside it as the default output folder (ADR 0045) and `assets/` for the user's own files (ADR 0051), overridden by environment variables with the `SYREN_` prefix: `ASSETS_DIR`, `OUT_DIR`, `PROFILES_DIR`, `PROJECTS_DIR`, `LAYOUT`, `LAYOUT_SCRIPT`, `BLENDER_BIN`, `BLENDER_HOST`, `BLENDER_PORT` (9876), `BLENDER_TIMEOUT` (30 s), `RENDER_TIMEOUT` (600 s).

**Projects (ADRs 0042, 0043, 0054):** `<projects_dir>/<name>/<name>.blend` with a `manifest.json` beside it, by default in `Documents/Syren`. Renders stay apart in `out/<project>/NNNN.<ext>` with a json beside each, named after the open `.blend` file (or `untitled`). Every tool that changes a scene marks it as `created` or `edited` with syren, so a project is recognised after it is moved or renamed. A file that syren never changed is saved without a mark or a manifest.

**Layers:** `cli` -> `mcp_server` (assembles the server) -> `tools` (one module per domain: tools, instructions, validation, readback checks) -> `bridge` (socket client, snippet builder) -> `blender_side` (self-contained bpy modules for objects, camera, render, probe). Also `profiles` and `formats` (registries), the `dataset` package with `dataset` (adding and exporting images), `state` (the state file with its lock, numbers and splits), `index` (index.json), `samples` (made-up images for trying a layout), `layouts`, `layout_writer` and `layout_library` (layout files) and `regions` (visible boxes), and `config`. Only the names in `syren.dataset.__all__` are public (ADR 0082). `rendering` renders an image and adds it to a dataset without MCP, for every way in (ADR 0076).

## Done

**Releases:** v0.1.0 (foundation), v0.2.0 (scene building), v0.3.0 (cameras, rendering, device profiles, quality gates), v0.4.0 (scene inspection and editing, projects, masks, datasets), v0.5.0 (the syren name, licence, PyPI), v0.5.1 (`syren setup`). `main` is at v0.5.1. Not released yet, on `dev`: `syren doctor`, the Syren bookmark, the `masks` switch and layout files.

**Project foundation (ADRs 0001 to 0019)**
- uv environment on Python 3.13, unit tests on 3.11 to 3.14, ruff, basedpyright, four pytest tiers (unit, bpy, integration, live), pre-commit and pre-push hooks.
- Git workflow: Angular commits, dev to main releases with semver and a generated changelog, worktrees for parallel work, ADR tracking with `scripts.adr`.
- Repository checks: `scripts.check_conventions`, `scripts.check_text`, `scripts.release`.
- Reusable CI workflows, Dependabot through dev, branch rulesets for dev and main.
- The Blender Lab add-on 1.0.3 is in the package with its checksum, and `syren setup` installs it (ADRs 0016, 0052, 0065).
- `syren setup` also offers a Syren bookmark to the projects folder in Blender's file window (ADR 0054), and `syren doctor` checks the whole setup and prints a fix for each failure (ADR 0068).

**Blender connection (ADR 0011):** socket client for the add-on, a snippet builder for self-contained blender-side modules, and the `ping`, `blender_status` and `execute_blender_code` tools.

**Scene building (ADRs 0020 to 0024):** true-scale boxes and cylinders from millimetres with base-centre origins and size readback, parenting without moving, and per-object labels for dataset masks.

**Cameras (ADR 0025):** a level camera aimed at an object or point, placed in the frame with `frame_offset_pct`, reporting whether the target is fully in frame.

**Rendering (ADR 0026):** `out/<project>/NNNN.<ext>` plus `NNNN.json` with pose, optics, intrinsics and aim. PNG and JPEG, engine and device as arguments.

**Detail of the sensor (ADR 0093):** a camera that uses part of its sensor is rendered with the pixels that part has, and the server enlarges the image, masks, depth, normals and boxes to the size of the photo.

**Masks (ADRs 0044, 0056):** `NNNN_mask.png` with label ids and `NNNN_objects.png` with object ids beside each image of a scene with labels, mapped to names in the json. Blender renders the object mask and the server makes the label mask from it.

**Depth, normals and boxes (ADR 0049):** on request, `NNNN_depth.png` in steps of 0.5 mm, `NNNN_normals.png` relative to the camera, and a visible and a full box per labelled object in the json.

**Datasets (ADR 0046):** `render_camera(dataset=...)` or `syren dataset export` saves each image through a layout, the default one or a user script with `save(render, out)`. Label ids stay the same within a dataset.

**Layout files (ADRs 0057, 0058):** the engine reads, checks and writes datasets from a JSON file, with splits and the built-in `hf_flat` and `yolo_detect`. The AI lists, tries and saves layouts with tools, people use `syren dataset`, and the `layout` setting picks one for new datasets (ADRs 0076, 0077). A dataset is locked while an image is added (ADR 0075).

**Device profiles (ADRs 0027, 0051):** 16 phones with 38 lenses and a compact camera with a zoom lens, each with a source and real aperture for depth of field, 12 lenses with a sourced 48, 50 or 64 MP mode, plus custom profiles from a photo or typed values, and lenses with a zoom range (ADR 0092). The built-in ones ship in the package and custom ones are kept beside the config file.

**Quality gates (ADRs 0028 to 0032):** merged coverage floor at 80 percent with diff coverage on pull requests into dev, extended ruff rules, lizard for length and duplication, strict typing for `src`.

**Verification (2026-12-13, `dev`):** 979 unit and bpy tests pass, and all 27 integration tests pass against a local Blender 5.3.

## Priorities

| Label | Meaning | Pick it when |
|---|---|---|
| P0 Now | Unblocks parallel work or fixes a stale foundation | First |
| P1 Next | Serves the core goal, a labelled dataset from true-scale renders | P0 is claimed or done |
| P2 Later | Useful, not on the critical path | P1 is claimed or blocked |
| P3 Someday | Needs data, an ADR or a decision first | The decision is recorded |

Focus order:
1. Batch shots [#63](https://github.com/vanessadp17/syren/issues/63), starting with the shot-list schema [#64](https://github.com/vanessadp17/syren/issues/64).
2. The real-phone comparison [#70](https://github.com/vanessadp17/syren/issues/70), starting with the capture protocol [#71](https://github.com/vanessadp17/syren/issues/71).

## Roadmap

| Feature | Priority | Issue | ADRs | Status |
|---|---|---|---|---|
| Split `mcp_server.py` into tool modules | P0 | [#18](https://github.com/vanessadp17/syren/issues/18) | 0033 | Done |
| Issues and project board for planning | P0 | [#26](https://github.com/vanessadp17/syren/issues/26) | 0034 | Done |
| Dataset output: masks, index, export, extra ground truth | P1 | [#32](https://github.com/vanessadp17/syren/issues/32) | 0024, 0026, 0044 to 0049 | Done |
| Dataset layouts as files: [#144](https://github.com/vanessadp17/syren/issues/144), [#145](https://github.com/vanessadp17/syren/issues/145), [#146](https://github.com/vanessadp17/syren/issues/146) | P1 | [#143](https://github.com/vanessadp17/syren/issues/143) | 0056 to 0058, 0075 to 0077 | Done |
| Scene inspection and editing: read, edit, materials, lights, shapes, import | P1 | [#45](https://github.com/vanessadp17/syren/issues/45) | 0020 to 0024 | Done |
| Project management: new, open, save, manifest | P1 | [#56](https://github.com/vanessadp17/syren/issues/56) | 0026, 0041 to 0043 | Done |
| Cameras and batch shots | P1 | [#62](https://github.com/vanessadp17/syren/issues/62) | 0025, 0027 | Not started |
| Accuracy verification: real phone, live tier, GPU vs CPU | P1 | [#69](https://github.com/vanessadp17/syren/issues/69) | 0006, 0027 | Not started |
| MCP surface and CLI: image results, resources, progress, CLI, API docs, config, HTTP | P2 | [#76](https://github.com/vanessadp17/syren/issues/76) | 0011 to 0013 | Not started |
| Camera profiles, layouts and projects from the terminal: [#219](https://github.com/vanessadp17/syren/issues/219), [#220](https://github.com/vanessadp17/syren/issues/220) | P2 | [#218](https://github.com/vanessadp17/syren/issues/218) | 0098, 0099 | #219 can start now, #220 waits for #68 |
| Packaging: PyPI, `syren setup`, `syren doctor` | P2 | [#88](https://github.com/vanessadp17/syren/issues/88) | 0009, 0016, 0051, 0052, 0054, 0064, 0065, 0068 | Done |
| COCO, Pascal VOC and YOLO segmentation layouts: [#152](https://github.com/vanessadp17/syren/issues/152), [#153](https://github.com/vanessadp17/syren/issues/153) | P2 | [#147](https://github.com/vanessadp17/syren/issues/147) | 0057, 0059 | Waits for #187 and #188 |
| Find visible boxes faster | P2 | [#149](https://github.com/vanessadp17/syren/issues/149) | 0059 | Done |
| Spatial fields in datasets: [#154](https://github.com/vanessadp17/syren/issues/154) | P2 | [#148](https://github.com/vanessadp17/syren/issues/148) | 0057, 0060 | Can start now |
| Package structure and public modules: [#187](https://github.com/vanessadp17/syren/issues/187), [#188](https://github.com/vanessadp17/syren/issues/188), [#189](https://github.com/vanessadp17/syren/issues/189) | P2 | [#186](https://github.com/vanessadp17/syren/issues/186) | 0082 | Can start now |
| Phone image look | P3 | [#84](https://github.com/vanessadp17/syren/issues/84) | 0027 | Needs calibration photos |
| Live runs, the frame ring and streaming | P3 | [#150](https://github.com/vanessadp17/syren/issues/150) | 0036 to 0038 | 0036 and 0037 need changes first |

Standalone issues: CI tiers on dev pull requests [#27](https://github.com/vanessadp17/syren/issues/27) (done), README walkthrough [#28](https://github.com/vanessadp17/syren/issues/28) (P2), Windows `uv sync` note [#30](https://github.com/vanessadp17/syren/issues/30) (P2), Git LFS [#31](https://github.com/vanessadp17/syren/issues/31) (closed, see Open decisions).

## Parallel work

These can be worked on at the same time, because each one mostly owns its own modules:

| Work | Owns |
|---|---|
| Batch shots [#63](https://github.com/vanessadp17/syren/issues/63) | new `blender_side/batch.py`, `tools/batch.py` |
| Real-phone comparison [#70](https://github.com/vanessadp17/syren/issues/70) | new `docs/accuracy.md`, `scripts/compare_photo.py` |

Known overlaps: spatial fields [#154](https://github.com/vanessadp17/syren/issues/154) and outlines [#152](https://github.com/vanessadp17/syren/issues/152) both edit the field table in `layout_writer.py`. Expect a small rebase. The move of the dataset modules [#187](https://github.com/vanessadp17/syren/issues/187) touches the files that [#152](https://github.com/vanessadp17/syren/issues/152), [#153](https://github.com/vanessadp17/syren/issues/153) and [#154](https://github.com/vanessadp17/syren/issues/154) edit, so it goes first.

## Open decisions

Each needs an ADR before its code starts (label `needs-adr`):
- Per-domain tool modules ([#19](https://github.com/vanessadp17/syren/issues/19)).
- Shot-list schema ([#64](https://github.com/vanessadp17/syren/issues/64)).
- Planes, metadata and readers of the frame ring ([#150](https://github.com/vanessadp17/syren/issues/150)).
- MCP over the network: login, permissions and what stays off ([#83](https://github.com/vanessadp17/syren/issues/83)).
- Config file format and phone image look (P3, later).
- Git LFS ([#31](https://github.com/vanessadp17/syren/issues/31)): not needed until we ship real meshes or textures. Then choose between pointer files on PyPI with the real files downloaded after, and a separate install for the assets.

## Risks

- The Blender tiers run on a dev pull request only when it changes the listed files (ADR 0078), so a change elsewhere, or a commit pushed straight to `dev`, can still break an integration test until the release.
- Real-world accuracy, the GPU path and GUI Blender have never been verified ([#69](https://github.com/vanessadp17/syren/issues/69)).
- Integration tests need a local Blender 5.3 per contributor and skip silently without one; `syren doctor` ([#90](https://github.com/vanessadp17/syren/issues/90)) would make setup failures clearer.
