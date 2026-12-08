# 0035. Hold mcp at major version 1

- Status: Accepted
- Date: 2026-12-08
- Implemented: Yes
- Commits: [5582ffc](https://github.com/vanessadp17/blender-lab-mcp/commit/5582ffc813556abb8e26dbf794adcef497a0eae3)

## Context

Dependabot widened the `mcp<2` bound and moved the lock to mcp 2.3.0, grouped with an unrelated build backend update. mcp 2 removes `mcp.server.fastmcp` in favour of `MCPServer`, removes the in-memory test session the unit tests use, renames result fields and changes which tool exceptions reach the client as tool errors. The server does not import under it. mcp 1.x still receives security fixes.

## Decision

Keep `mcp>=1.2,<2` and tell Dependabot to ignore major mcp updates, so minor and patch releases of 1.x and every other dependency keep flowing through the grouped pull request. Moving to mcp 2 is planned work with its own ADR, not a dependency bump.

## Consequences

The grouped Dependabot pull request stays green. New mcp 2 features are not available until the migration, and the ignore rule must be removed as part of it.
