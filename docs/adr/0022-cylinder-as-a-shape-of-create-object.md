# 0022. Cylinder as a shape of create_object

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Legs, pipes and cans are cylinders, and a box cannot describe them. A cylinder is sized by a diameter and a height, not by three extents.

## Decision

create_object takes shape "cylinder" with diameter_mm and height_mm, while a box keeps size_mm. Arguments that do not belong to the shape are rejected before Blender is called. The cylinder is a 64 sided prism built from vertices, with its origin at the centre of the base, so its x and y extents equal the diameter exactly.

## Consequences

The host checks the readback against the diameter and height like it does for a box. Shape specific arguments live on one tool instead of one tool per shape.
