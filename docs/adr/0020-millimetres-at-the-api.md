# 0020. Millimetres at the API

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [2e1fda9](https://github.com/vanessadp17/blender-lab-mcp/commit/2e1fda9e81b795f5cfa3a7582bead48b23251c6e), [55055ee](https://github.com/vanessadp17/blender-lab-mcp/commit/55055eeb71673279fcb2edb8dd3cb8c0e79e12b3)

## Context

Real objects and device optics are specified in millimetres, while Blender works in metres by default. A silent unit mix-up makes objects ten or a thousand times too large or small.

## Decision

Every tool takes and returns lengths in millimetres. Blender-side code converts at the boundary using the scene's scale_length, and reports sizes back in millimetres from the live objects. The host compares the reported size with the request and fails the tool call on a mismatch.

## Consequences

Callers never see Blender units. A scene with a non-default scale_length still gives correct sizes, at the cost of one conversion factor in every blender-side function.
