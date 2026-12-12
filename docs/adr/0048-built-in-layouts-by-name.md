# 0048. Built-in layouts by name

- Status: Superseded by 0057
- Date: 2026-12-12
- Implemented: No
- Commits: none

## Context

Training tools expect known dataset types, such as COCO and YOLO. A user can write a layout script for each (0046), but many people need the same few, and they are easy to get subtly wrong.

## Decision

A later version ships more layouts and picks them by name: `blab dataset export shop --layout coco`, and a `layout` setting for datasets made while rendering. The name of today's layout is `default`. A name and a script cannot be combined.

Each type is one function with the signature user scripts already have, `save(render, out) -> None`. A table maps names to functions, one enum member and one row per type, as image formats do in `formats.py`. That table is the factory. There are no layout classes and no plugin system, because a script already covers a type that is not in the table. The table is added together with the second layout and not before.

The renders already hold what these types need: the object mask and the object list give COCO its instances and YOLO its boxes. Each type gets its own ADR for what it has to settle: polygons or run-length encoding for COCO, and for YOLO class ids that start at 0, `data.yaml` and how images are split.

## Consequences

A new type is one function, one row and its tests, and a built-in layout can be copied as the start of a script. A layout is called once per image, so COCO has to read and rewrite its single annotation file each time, which gets slower as a dataset grows. If that becomes a problem, that ADR can add a step at the end of an export.
