# 0023. Parent objects without moving them

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [c1e9b3e](https://github.com/vanessadp17/blender-lab-mcp/commit/c1e9b3ee76ff932d5d5bb3043d087c615ada93bd), [5dd5496](https://github.com/vanessadp17/blender-lab-mcp/commit/5dd5496131daae75d3d72cc3ac2a54eba360cf8c), [a46f6df](https://github.com/vanessadp17/blender-lab-mcp/commit/a46f6dfd22a79a0075ea16465de58514fa5671be)

## Context

A table is built as a parent with named child parts, so labels can go on each part and on the whole. Parenting in Blender can shift a child, because its location becomes relative to the parent.

## Decision

create_object takes an optional parent_name. location_mm stays a world position: the parent inverse matrix cancels the parent transform, so the child does not move. A parent that does not exist is an error raised before anything is created.

## Consequences

Parts can be placed from drawings in one coordinate frame. The result reports parent_name, or null when there is none. Moving the parent afterwards moves its children.
