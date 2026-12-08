# 0021. Primitives from mesh data with a base-centre origin

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [2e1fda9](https://github.com/vanessadp17/blender-lab-mcp/commit/2e1fda9e81b795f5cfa3a7582bead48b23251c6e)

## Context

Blender operators depend on context and add primitives with the origin at the geometric centre, and scaling an object to size leaves its scale different from one.

## Decision

Primitives are built from true-size vertices through the data API, with object scale kept at one. The origin sits at the centre of the base, so a location with z zero puts the object on the floor.

## Consequences

Dimensions can be read back directly and objects work headless without a context. Each new shape needs its own vertex builder.
