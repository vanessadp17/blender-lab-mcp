# 0014. Dependabot through dev as patch

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [f505693](https://github.com/vanessadp17/blender-lab-mcp/commit/f505693c3e9f74795b5230ec0db300bfd3e33be3), [89bf71f](https://github.com/vanessadp17/blender-lab-mcp/commit/89bf71f4763a8d6b2382290edf2e671ed3eef31b), [14b7840](https://github.com/vanessadp17/syren/commit/14b78408c0730aeae2acfb12309d2bf45a513bc2)

## Context

Dependency updates should follow the normal path and be counted in releases.

## Decision

dependabot.yml targets dev, uses the build(deps) prefix and the patch label, and groups updates weekly. Release bumping treats build(deps) as PATCH.

## Consequences

Weekly PR noise, reduced by grouping.
