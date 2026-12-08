# Project status

Last updated 2026-12-08. Covers the whole project: tooling, scene building, cameras, rendering, device profiles and the dataset goal.

Goal: an AI builds true-scale scenes in Blender and renders them through virtual cameras modelled on real phones, with pose and lens data saved beside every image, so the output can become a labelled dataset.

## Current surface

**MCP tools (9, official `mcp` SDK, stdio)**

| Tool | Purpose |
|---|---|
| `ping` | server version and the assets and output directories |
| `blender_status` | connection check, Blender version, scene units |
| `execute_blender_code` | run arbitrary Python in Blender, returns `result`, stdout, stderr |
| `create_object` | box or cylinder in mm, with `parent_name` and `label`, size read back |
| `create_camera` | real optics from a profile or typed values, aimed at an object or point, `frame_offset_pct`, `f_number`, `focus_mm` |
| `render_camera` | png or jpeg, cycles, eevee or workbench, cpu or gpu, writes image and json |
| `list_profiles` | built-in and custom device profiles with their lenses |
| `profile_from_photo` | custom lens from a jpeg's EXIF |
| `save_profile` | custom lens from typed values |

**Server instructions:** one prompt text sent to the AI client describing units, tools and profiles.

**CLI (`blab`):** `serve` and `version` only. No command runs a render or a scene without an AI client.

**Configuration:** environment variables with the `BLAB_` prefix: `ROOT`, `ASSETS_DIR`, `OUT_DIR`, `PROFILES_DIR`, `BLENDER_HOST`, `BLENDER_PORT` (9876), `BLENDER_TIMEOUT` (30 s), `RENDER_TIMEOUT` (600 s).

**Projects:** a project is the name of the open `.blend` file (or `untitled`). Renders go to `out/<project>/NNNN.<ext>` with a json beside each. Nothing else in the server knows about projects.

**Layers:** `cli` -> `mcp_server` (tools, validation, readback checks) -> `bridge` (socket client, snippet builder) -> `blender_side` (self-contained bpy modules for objects, camera, render, probe). Also `profiles` and `formats` (registries) and `config`.

## Done

**Project foundation (ADRs 0001 to 0019, v0.1.0)**
- uv environment on Python 3.13, ruff, basedpyright, four pytest tiers (unit, bpy, integration, live), pre-commit and pre-push hooks.
- Git workflow: Angular commits, dev to main releases with semver and a generated changelog, worktrees for parallel work, ADR tracking with `scripts.adr`.
- Repository checks: `scripts.check_conventions`, `scripts.check_text` (no emojis or invisible characters), `scripts.release`.
- Reusable CI workflows (lint, conventions, test tiers, release check), Dependabot through dev, branch rulesets for dev and main.
- The Blender Lab add-on 1.0.3 is vendored with its checksum (ADR 0016). The `blab` CLI has `serve` and `version`.

**Blender connection (ADR 0011)**
- Socket client for the add-on, and a snippet builder that sends self-contained blender-side modules as source.
- Tools `ping`, `blender_status` and `execute_blender_code`.

**Scene building (ADRs 0020 to 0024)**
- `create_object` builds true-scale boxes and cylinders from millimetres, origin at the base centre, and reads sizes back to fail on a mismatch.
- `parent_name` parents without moving the child.
- `label` is stored per object as a custom property, ready for dataset masks.

**Cameras (ADR 0025)**
- `create_camera` aims a level camera at an object or a point, with `frame_offset_pct` for placing the target in the frame.
- It reports where the target landed and whether it is fully in frame.

**Rendering (ADR 0026)**
- `render_camera` writes `out/<project>/NNNN.<ext>` plus `NNNN.json` (pose, optics, intrinsics, aim).
- Formats are a registry (PNG and JPEG). Engine and device are arguments.

**Device profiles (ADR 0027)**
- 16 phones with 41 lenses (Galaxy, iPhone, Pixel), each with a sourced EXIF origin, and real aperture for depth of field.
- `list_profiles`, `profile_from_photo` and `save_profile` for custom profiles.

**Quality gates (ADRs 0028 to 0032)**
- Merged coverage gate at 80 percent plus diff coverage on pull requests, extended ruff rules, complexity and cleanup rules, lizard for function length and duplication, strict typing for `src`.
- Status: these are implemented and marked on `dev`. The ADR marking and the last refactor and CI commits also sit on the `ci/quality-gates` and `docs/mark-quality-adrs` worktree branches, which may be duplicates to clean up.

**Verification:** the last recorded run was 338 unit and bpy tests passing and 10 integration tests passing against a local Blender 5.3, before the quality gate work. I could not re-run the suite for this update because `uv sync` failed on a locked `blab.exe`.

## Left to do

**Core goal: dataset output**
- [ ] Segmentation masks from the object labels, using Cryptomatte or object index passes. A part and its whole each carry a label, but nothing maps labels to mask ids yet.
- [ ] A combined metadata index built from the `out/` folder, plus an export layout for training use (ADR 0026 leaves this to the dataset step).
- [ ] Other ground-truth outputs if wanted: depth, bounding boxes, normals.

**Phone image look (deferred in ADR 0027)**
- [ ] Exposure, tone mapping, HDR, noise, vignetting, chromatic aberration and jpeg compression per device. This needs calibration photos from the real phone.

**Project management (none exists as a tool)**
- [ ] Open, create, save and close a `.blend` project. The project name comes from the file the user opened in Blender, and an unsaved scene renders into `out/untitled/`.
- [ ] Choose or name a project from the API, instead of reading it off the Blender session.
- [ ] Reset or clear a scene, list what is in it, and delete objects.
- [ ] Per-project settings and a project manifest (units, seed, profile, shot list) beside the renders.

**API and MCP surface**
- [ ] Read tools: list objects, get an object's size, position, parent and label, list cameras, list renders. Today only `execute_blender_code` reads the scene.
- [ ] MCP resources and prompts (the profiles, renders and metadata as resources, a scene-building prompt). Only tools exist today.
- [ ] Tool results for renders could return the image itself, not just a path.
- [ ] Progress reporting and cancellation for long renders, and MCP structured output schemas for tool results.
- [ ] Other transports besides stdio, such as HTTP, and authentication if the server is ever remote.
- [ ] Tool versioning and a documented API reference. Descriptions in the code are the only documentation.
- [ ] CLI commands beyond `serve` and `version`: list profiles, render a scene file, run a batch without an AI client.
- [ ] Config file support. Settings are environment variables only.

**Scene tooling**
- [ ] Materials and lights as tools. Today only `execute_blender_code` can set colours or add a light.
- [ ] More shapes, and importing meshes and textures from `assets/` (it holds only profiles today).
- [ ] Moving, re-aiming or deleting existing objects and cameras, and a way to reset or save a scene.
- [ ] Batches of several shots or several cameras of one scene, for dataset-scale runs.

**Camera realism**
- [ ] Alternative resolutions, such as 48 MP, 16:9 and video modes.
- [ ] Explicit `rotation_deg` and parenting cameras.
- [ ] Lens distortion and rolling shutter, skipped on purpose (ADR 0027).
- [ ] Remote Blender hosts. Renders need Blender on the same machine today.

**Verification gaps**
- [ ] The tools have not been checked against a running GUI Blender, only headless.
- [ ] The Cycles GPU path ran locally but was never compared against a CPU render.
- [ ] A photo-to-render comparison with a real phone: photograph a table of known size, build a profile from that photo, recreate the scene and compare. This is the best test of real-world accuracy.
- [ ] CI runs the bpy and integration tiers only on pull requests into `main`, so the camera and render tests have not run on GitHub, and new blender-side lines are only coverage-checked there (ADR 0028).
- [ ] The `live` tier has no tests yet.
- [ ] Re-run the full suite and refresh the test counts after fixing the local environment.

**Release and housekeeping**
- [ ] Cut a release. `main` is at v0.2.0 and `dev` has the camera, render and profile features plus the quality gates since then (`scripts.release prepare`, then a pull request into `main`, which also runs the full CI tiers).
- [ ] Merge or delete the leftover worktree branches `ci/quality-gates`, `docs/mark-quality-adrs` and `chore/release`.
- [ ] Packaging: publish to PyPI or give a one-command install, and a Blender add-on install check in `blab`.
- [ ] The README has no usage walkthrough for the camera, render and profile tools, and its status line does not mention the quality gates.
- [ ] ADR 0014 (Dependabot) is only partly implemented. ADR 0004 is superseded by 0029, so the ADR text should be checked for consistency.
- [ ] Large assets should move to Git LFS once real meshes or textures arrive (see `assets/README.md`).
