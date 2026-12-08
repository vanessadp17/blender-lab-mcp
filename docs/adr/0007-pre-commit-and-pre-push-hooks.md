# 0007. Pre-commit and pre-push hooks

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Direct commits to dev are allowed, so local checks must stand in for a PR gate.

## Decision

pre-commit runs format, lint, text hygiene and file hygiene. commit-msg checks conventions. pre-push runs lint, types and unit tests.

## Consequences

Pushes take a few seconds longer. Hooks can be bypassed with --no-verify, so CI checks everything again.
