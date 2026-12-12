# 0050. Materials and lights

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [1186958](https://github.com/vanessadp17/blender-lab-mcp/commit/11869588a4f5641c92cbb15753f062ad61a2a80b), [77c9a38](https://github.com/vanessadp17/blender-lab-mcp/commit/77c9a3856ff57f875c53105b9fdb87f2aaea8ea1), [bcd48ef](https://github.com/vanessadp17/blender-lab-mcp/commit/bcd48ef0b594555566fa1596666706c6591a347b), [cceb6d8](https://github.com/vanessadp17/blender-lab-mcp/commit/cceb6d84d319de03841249d70f2c2c0ad2755684), [63aa5e4](https://github.com/vanessadp17/blender-lab-mcp/commit/63aa5e4ba9c315465c2033fc914bebed003e86fd), [201d279](https://github.com/vanessadp17/blender-lab-mcp/commit/201d279401f47d2f17d26aeb10667f69a3945ca5)

## Context

A scene built with the tools is grey and lit only by whatever the file already holds. Colouring an object or adding a light took raw bpy code through execute_blender_code, which skips the guarantees the other tools give: real units at the API and readback of what Blender actually did.

## Decision

Colours cross the API as sRGB hex strings such as `#C0392B`, the form people and models already use. Blender stores colours linear, so the tool layer converts hex to linear RGB before sending and converts the readback to hex again to check it and to report it.

set_material gives a mesh object its own material, named after the object, and replaces all of its material slots with that one. Calling it again updates the same material instead of adding another. It sets Base Color on the Principled BSDF and the viewport colour, so solid view matches the render. Objects that are not meshes are refused.

add_light adds a point, area or sun light. Point and area lights take power_w, Blender's light power in watts. A sun takes irradiance_w_m2 instead, because a sun has no position and its strength is irradiance, not power; each kind refuses the other field. An area light is a square whose side is size_mm, 1000 by default. A light is white unless given a colour. Area and sun lights point straight down unless aimed at target_name, the centre of an object's bounding box, or at the world point look_at_mm, as cameras are; a point light shines every way, so aiming it is refused. The aim is worked out with standard-library trigonometry, because blender-side code imports only the standard library and bpy.

Both tools return what Blender holds afterwards and fail when it differs from the request: the colour, power or irradiance, location and size in millimetres, and the direction a light points as a unit vector. They live in blender_side/look.py and tools/look.py.

## Consequences

A render can be coloured and lit with tools alone and checked after each step. Materials stay deliberately simple: one base colour per object, no textures, roughness or emission. Light power is Blender's own measure, so it is right for relative brightness between lights but is not a calibrated photometric quantity.
