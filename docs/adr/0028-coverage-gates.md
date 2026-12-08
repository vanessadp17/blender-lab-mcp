# 0028. Coverage gates

- Status: Accepted
- Date: 2026-12-08
- Implemented: Yes
- Commits: [4310b9d](https://github.com/vanessadp17/blender-lab-mcp/commit/4310b9d738efd510b1dd15b6030e38ab9a9a1963), [d231e90](https://github.com/vanessadp17/blender-lab-mcp/commit/d231e90ccfb731915e8a63c2c83d2b48d6133715), [ad6576c](https://github.com/vanessadp17/blender-lab-mcp/commit/ad6576c5fcfcab2589a284646dd5d627c2578299)

## Context

CI collected coverage per tier but enforced nothing, so untested code could land. The blender_side code is only exercised by the bpy and integration tiers, which run only on pull requests to main.

## Decision

One coverage job merges every tier's data and fails under 80 percent total. On pull requests to dev, diff-cover fails when changed lines are not fully covered. Release pull requests to main skip it, because they bundle changes that were each checked in their own pull request. Pull requests to dev measure without blender_side because its tiers do not run there. The threshold lives in the CI job, not in pyproject, so sharded test jobs never fail on a partial total.

## Consequences

New blender_side lines are only checked by the merged floor, on pull requests to main. The floor is a ratchet: raise it as coverage grows and never lower it.
