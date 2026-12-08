# 0007. Pre-commit and pre-push hooks

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [53a1402](https://github.com/vanessadp17/blender-lab-mcp/commit/53a1402ae2a310b775fcb553e4aefdf593b2fdd5), [58732fd](https://github.com/vanessadp17/blender-lab-mcp/commit/58732fd8feef5ac59a2e1a438a47f9b6d811ff16)

## Context

Direct commits to dev are allowed, so local checks must stand in for a PR gate.

## Decision

pre-commit runs format, lint, text hygiene and file hygiene. commit-msg checks conventions. pre-push runs lint, types and unit tests.

## Consequences

Pushes take a few seconds longer. Hooks can be bypassed with --no-verify, so CI checks everything again.
