# 0023. Parent objects without moving them

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

A table is built as a parent with named child parts, so labels can go on each part and on the whole. Parenting in Blender can shift a child, because its location becomes relative to the parent.

## Decision

create_object takes an optional parent_name. location_mm stays a world position: the parent inverse matrix cancels the parent transform, so the child does not move. A parent that does not exist is an error raised before anything is created.

## Consequences

Parts can be placed from drawings in one coordinate frame. The result reports parent_name, or null when there is none. Moving the parent afterwards moves its children.
