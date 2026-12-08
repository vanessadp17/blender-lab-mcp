# 0018. Minimal comments

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [5a8825d](https://github.com/vanessadp17/blender-lab-mcp/commit/5a8825dd17f85c04d96e15159490dcd66e591503), [9f342ae](https://github.com/vanessadp17/blender-lab-mcp/commit/9f342ae0e948d771d8bb4e435e5979b099d6dbee)

## Context

Code should be readable on its own, and comments drift from code.

## Decision

Comment only when absolutely necessary: one line, why not what. No banners, no restating code, no commented-out code. Ruff ERA catches commented-out code.

## Consequences

Only partly automatable, so review and CLAUDE.md carry the rest.
