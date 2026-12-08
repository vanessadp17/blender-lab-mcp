# 0028. Coverage gates

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

CI collected coverage per tier but enforced nothing, so untested code could land. The blender_side code is only exercised by the bpy and integration tiers, which run only on pull requests to main.

## Decision

One coverage job merges every tier's data and fails under 80 percent total. On pull requests, diff-cover fails when changed lines are not fully covered. Pull requests to dev measure without blender_side because its tiers do not run there. The threshold lives in the CI job, not in pyproject, so sharded test jobs never fail on a partial total.

## Consequences

New blender_side lines are only checked for coverage on pull requests to main. The floor is a ratchet: raise it as coverage grows and never lower it.
