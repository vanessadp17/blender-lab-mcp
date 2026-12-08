# 0018. Minimal comments

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Code should be readable on its own, and comments drift from code.

## Decision

Comment only when absolutely necessary: one line, why not what. No banners, no restating code, no commented-out code. Ruff ERA catches commented-out code.

## Consequences

Only partly automatable, so review and CLAUDE.md carry the rest.
