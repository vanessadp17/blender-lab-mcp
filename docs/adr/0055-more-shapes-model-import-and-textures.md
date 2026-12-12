# 0055. More shapes, model import and textures

- Status: Accepted
- Date: 2026-12-12
- Implemented: No
- Commits: none

## Context

Scenes could only hold boxes and cylinders, so anything else took raw bpy code, without the true-size guarantees of create_object. Real objects come as model files, which carry their own units and axes: an OBJ has no unit at all, glTF is in metres with Y up, and a file may hold several parts under transformed nodes. A model that lands 1000 times too large, or turned on its side, would spoil every render made from it without any error.

## Decision

create_object gains two shapes built from mesh data, as in 0021. A sphere takes diameter_mm and has its origin at its bottom; it has 64 segments and 32 rings, so vertices lie on every axis and its extents equal the diameter. A plane takes size_mm with two values, lies flat at the height of its location with its origin at its centre, and reads back as [x, y, 0].

import_model reads .obj, .gltf and .glb files from `assets/models/` in the user's blender-lab folder, and textures come from `assets/textures/` beside it, next to `assets/camera_profiles/` (0051). Paths are relative to those folders and a path that leaves them is refused. Blender runs on the same machine, so the tool sends it the resolved path.

An OBJ must say which unit its numbers are in, m, cm or mm, because a default would silently be wrong for many files. glTF is metres by definition and takes no other unit.

Units are converted in one place. Blender's OBJ importer ignores the scene's unit scale but its glTF importer divides by it, so import_model sets the unit scale to one while an importer runs and restores it after. Every file then arrives as its own numbers, and one bake multiplies each vertex by the file unit in metres divided by the scene's unit scale. The bake also applies each part's world transform, which carries the importer's Y-up to Z-up turn and any node scale, so every part ends with scale one and its dimensions are its true size.

Parts stay separate objects so they can be labelled, moved and masked one by one. Each part's origin moves to the centre of its own base. Non-mesh nodes such as glTF empties, cameras and lights are dropped. The parts are moved together so the base centre of their combined bounds sits at location_mm, and are parented without moving (0023) to a new empty named after the import. A label is set on the empty and on every part, since masks only see labelled meshes. Importers are operators, the one exception to building through the data API in 0021, because Blender has no other importer; the new objects are found by comparing the objects before and after, and are removed again if the import fails.

import_model returns the combined size, the location and each part's size, read back from Blender, with the unit and factor it applied. With expected_size_mm it fails when any axis is more than 1 % off, which catches a wrong unit or a wrong file.

set_material takes a texture instead of a base colour. With texture_size_mm the image repeats at that real size, projected from object coordinates onto every side, so it needs no UV map and works on primitives. Without it the mesh's UV map is used, and a mesh without one is refused.

## Consequences

Scenes can hold real models at checked sizes, and a unit mistake fails loudly instead of rendering. The unit rule holds whatever Blender's importers do with the scene unit, because they never see it. Imported parts lose any node hierarchy below the new parent, and a file's own cameras and lights are not kept. Textures repeated at a real size are projected, not unwrapped, so they suit surfaces and materials rather than printed labels, which need the model's own UVs. Blender's box projection lays an image's x along world y on faces that look up or down, so there the image is mirrored across its diagonal; the repeat size is still exact.
