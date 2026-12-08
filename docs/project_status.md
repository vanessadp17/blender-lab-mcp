# Project status

Last updated 2026-12-08.

## Done

**Foundation (ADRs 0001 to 0019, release v0.2.0)**
- uv environment, ruff, basedpyright, four test tiers (unit, bpy, integration, live), pre-commit hooks, CI workflows, and the git workflow with worktrees and ADRs.
- The MCP server talks to Blender through the vendored Blender Lab add-on socket, with `blender_status` and `execute_blender_code`.

**Scene building (ADRs 0020 to 0024)**
- `create_object` builds true-scale boxes and cylinders from millimetres, with the origin at the base centre. It reads sizes back and fails on a mismatch.
- Parenting (`parent_name`) places children in world space without moving them.
- `label` is stored per object, ready for dataset masks.

**Cameras (ADR 0025)**
- `create_camera` aims a level camera at an object (bounding box centre) or a point.
- `frame_offset_pct` places the target at a percent offset in the frame.
- It reports where the target landed and whether it is fully in frame.

**Rendering (ADR 0026)**
- `render_camera` writes `out/<project>/NNNN.<ext>` plus `NNNN.json`.
- Formats are a registry, so adding one is a table row. PNG and JPEG exist today.
- Engine and device are arguments, with a longer render timeout.
- The metadata holds pose, optics, intrinsics and aim.

**Device profiles (ADR 0027)**
- 16 phones with 41 lenses are built in (Galaxy, iPhone, Pixel), each with a sourced EXIF origin.
- Real aperture gives depth of field.
- Custom profiles can be made from a photo's EXIF or from typed values.

**Verification:** 338 unit and bpy tests pass, and 10 integration tests pass against a local Blender 5.3. CI covers lint, unit and conventions on every change.

## Left to do

**Next on the roadmap**
- [ ] **Dataset output:** segmentation masks from the object labels, using Cryptomatte or object index passes. A part and its whole each carry a label, but nothing turns them into mask ids yet. A combined metadata index would be built here too.
- [ ] **Phone image look (deferred in ADR 0027):** exposure, tone mapping, HDR, noise, vignetting and jpeg compression per device. This needs calibration photos from the real phone.

**Scene tooling**
- [ ] Materials and lights as tools. Today only `execute_blender_code` can set colours or add a light.
- [ ] More shapes, and importing meshes and textures from `assets/`.
- [ ] Moving or re-aiming an existing camera, and batches of several shots or several cameras of one scene.

**Camera realism**
- [ ] Alternative resolutions, such as 48 MP, 16:9 and video modes.
- [ ] Lens distortion and rolling shutter, skipped on purpose (see ADR 0027).
- [ ] Explicit `rotation_deg`, and parenting cameras.
- [ ] Remote Blender hosts. Renders need Blender on the same machine today.

**Verification gaps**
- [ ] The tools have not been checked against a running GUI Blender, only headless.
- [ ] The Cycles GPU path ran in local tests but has not been compared against a CPU render.
- [ ] A photo-to-render comparison with a real phone: photograph a table of known size, build a profile from that photo, recreate the scene, and compare. This is the best test of real-world accuracy.
- [ ] CI runs the bpy and integration tiers only on pull requests into `main`, so they have not run on GitHub yet, including all the camera and render tests.

**Housekeeping**
- [ ] Cut a release. `dev` has two new features since v0.2.0 (`scripts.release prepare`, then a pull request into `main`, which also runs the full CI tiers).
- [ ] The README has no usage walkthrough for the camera, render and profile tools.
