# 0022. Cylinder as a shape of create_object

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [7aa6d40](https://github.com/vanessadp17/blender-lab-mcp/commit/7aa6d40740c4a336e632bb151c7fea2fb3a52ba3), [539b584](https://github.com/vanessadp17/blender-lab-mcp/commit/539b5842e796547aec4e7f718ed0631109ddcfca), [622791e](https://github.com/vanessadp17/blender-lab-mcp/commit/622791e1b5f5b2b2ead985cabf841683124ed71b)

## Context

Legs, pipes and cans are cylinders, and a box cannot describe them. A cylinder is sized by a diameter and a height, not by three extents.

## Decision

create_object takes shape "cylinder" with diameter_mm and height_mm, while a box keeps size_mm. Arguments that do not belong to the shape are rejected before Blender is called. The cylinder is a 64 sided prism built from vertices, with its origin at the centre of the base, so its x and y extents equal the diameter exactly.

## Consequences

The host checks the readback against the diameter and height like it does for a box. Shape specific arguments live on one tool instead of one tool per shape.
