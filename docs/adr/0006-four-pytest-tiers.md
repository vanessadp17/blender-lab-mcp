# 0006. Four pytest tiers

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Quick iteration needs a fast default loop, while correctness needs real Blender coverage.

## Decision

Tests live in tests/unit, tests/bpy, tests/integration and tests/live, and markers are applied by folder. Default runs skip live. When BLAB_REQUIRE_BPY or BLAB_REQUIRE_BLENDER is set, missing requirements fail instead of skip.

## Consequences

Four tiers to keep track of.
