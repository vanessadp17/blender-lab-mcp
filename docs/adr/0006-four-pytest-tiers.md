# 0006. Four pytest tiers

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [c1eef5f](https://github.com/vanessadp17/blender-lab-mcp/commit/c1eef5f959a8ccd394db317e292ac4d90c9f9444), [a5a710b](https://github.com/vanessadp17/blender-lab-mcp/commit/a5a710bc3119c745a70cf28a779b433000a7f5e8), [dd6a967](https://github.com/vanessadp17/blender-lab-mcp/commit/dd6a967875fbef68746b4b52e0fa0cd3b50d9446)

## Context

Quick iteration needs a fast default loop, while correctness needs real Blender coverage.

## Decision

Tests live in tests/unit, tests/bpy, tests/integration and tests/live, and markers are applied by folder. Default runs skip live. When BLAB_REQUIRE_BPY or BLAB_REQUIRE_BLENDER is set, missing requirements fail instead of skip.

## Consequences

Four tiers to keep track of.
