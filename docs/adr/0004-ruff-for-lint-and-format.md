# 0004. Ruff for lint and format

- Status: Superseded by 0029
- Date: 2026-12-07
- Implemented: Yes
- Commits: [5a8825d](https://github.com/vanessadp17/blender-lab-mcp/commit/5a8825dd17f85c04d96e15159490dcd66e591503)

## Context

AI-written code needs fast feedback in hooks and agent loops.

## Decision

Use Ruff for linting and formatting with rules E, F, W, I, UP, B, SIM, RUF, PT, ERA, PLE at line length 100. Docstring rules stay off.

## Consequences

No type checking, and rule sets change between releases, so the version is pinned in uv.lock.
