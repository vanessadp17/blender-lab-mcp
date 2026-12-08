# 0014. Dependabot through dev as patch

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Dependency updates should follow the normal path and be counted in releases.

## Decision

dependabot.yml targets dev, uses the build(deps) prefix and the patch label, and groups updates weekly. Release bumping treats build(deps) as PATCH.

## Consequences

Weekly PR noise, reduced by grouping.
