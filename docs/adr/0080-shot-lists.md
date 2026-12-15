# 0080. Shot lists

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [744a0d4](https://github.com/vanessadp17/syren/commit/744a0d45ddeb2ddd259baf935c52cb49ee3ab350), [ab75f29](https://github.com/vanessadp17/syren/commit/ab75f29ae666a8cd5473121c7ee554a67d434df4), [2c45f22](https://github.com/vanessadp17/syren/commit/2c45f221c10df400f6cff18ef8f74dcd74ed0025), [82e0132](https://github.com/vanessadp17/syren/commit/82e01323107c65e518556c714ac806f8dbf5363b), [8e3fdeb](https://github.com/vanessadp17/syren/commit/8e3fdeb4fe50bcb907dc16b6167c284515ad9a5e), [e8d56d2](https://github.com/vanessadp17/syren/commit/e8d56d2bd823524d1366461c820184440f32c5ad)

## Context

A dataset needs many views of one scene: other positions, other aims, other lenses and focus from the same place. Each view now takes a `create_camera` call and a `render_camera` call, and every new camera stays in the scene. Rendering is shared by every way in (0076), and the AI, `syren render` and the planned server (0070) all want to render such a list.

## Decision

`render_shots` renders a list of shots in one call. Its core is the module `syren.shots`, which imports nothing from MCP, and the tool in `tools/shots.py` only turns its arguments into a list.

A shot names an existing camera and gives only what changes. What it leaves out keeps the value the camera has, so the same place with another lens is a shot with a profile and a lens and nothing else. A shot may give:

- `location_mm`.
- An aim: `target_name` or `look_at_mm` with `frame_offset_pct` as in `create_camera` (0025), or `rotation_deg`, the same XYZ Euler angles in degrees that `rotate_object` and `get_object` use. For a camera, x is 90 when it looks level, y turns the horizon and z is the heading.
- Optics: `profile` and `lens` (0027), or `focal_length_mm`, `sensor_width_mm` and `resolution_px`, which override the profile as in `create_camera`.
- `f_number` and `focus_mm`.
- `split`, so that views that look almost the same go into one split (0076).

A camera that keeps its target is aimed at it again after it moves or gets other optics, so the target stays at its frame offset. A target object that has moved is followed. A camera with depth of field focuses on its target again, unless the shot gives `focus_mm`, and a camera without a target keeps its focus distance. A shot with other optics and no profile removes the profile and lens the camera had, because they no longer describe it. A profile without a lens takes `main`, as in `create_camera`.

A `split` given for the whole list is used by every shot that gives none. Without one, the shots that give none share one split, which `choose_split` picks once for all of them, because the views of one list look alike (0058). A dataset made from one list therefore has an empty `val`, which YOLO needs images in, so the tool text says to render another arrangement into it.

Engine, samples, device, format, quality, the dataset, its layout, and `masks`, `depth`, `normals` and `boxes` are given once for the whole list. A dataset with images that differ in these is uneven ground truth. With a layout, the same arguments are refused as for `render_camera`.

Everything that can be checked is checked before the first render: the ranges of each field, each profile and lens, each split, and in one call to Blender each camera and target name. A list with any fault renders nothing. The dataset is opened once.

The server renders the shots one after another, with one call to Blender to pose the camera and one to render, through `syren.rendering`. Each render has its own `render_timeout`. One call for the whole list would save about a millisecond a shot (0069), but would need the render and aim code copied into one module, because code sent to Blender is a single module.

Before the first shot the server saves the pose, optics and custom properties of each camera in the list, and it puts them back after the last one, also when a shot fails. A list leaves the scene as it found it, and the json of each image holds the pose that made it. Posing and restoring change the scene, so both go through `build_change` and the scene gets the mark (0054). A crash between the two then leaves a changed scene that has the mark too.

Other clients can change the scene between two shots. Before each shot and before the cameras are put back, the server asks Blender which project is open, which takes about a millisecond. When another project was opened, the list stops with an error that names both, and the cameras are not put back, because the cameras of that name now belong to the other project. Other changes inside the same project are accepted.

The list stops at the first shot that fails: Blender raises an error, an image is missing or empty, a render runs past its timeout, a target does not land where it was asked to, the layout refuses an image, or another client opened another project (0076). Such a cause usually holds for the shots after it too. The error names the shot that failed and lists the shots that were done. Their files and dataset images stay.

The result holds, for each shot, what the render returned and where the target landed, with `target_fully_in_frame` as `create_camera` reports it.

## Consequences

Moving, aiming and changing the optics of an existing camera is built here, which is most of editing cameras (#67). A long list holds the camera of the user for its whole run, and another client that moves that camera meanwhile has its change undone at the end. A list that stops because another project was opened leaves its cameras where the last shot put them, in a project that is no longer open. Shots in one list cannot use other render settings, so a test of several engines takes several lists. Two Blenders that render plain numbered images into one project can still pick the same number, which a later change fixes.
