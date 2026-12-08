# 0004. Ruff for lint and format

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

AI-written code needs fast feedback in hooks and agent loops.

## Decision

Use Ruff for linting and formatting with rules E, F, W, I, UP, B, SIM, RUF, PT, ERA, PLE at line length 100. Docstring rules stay off.

## Consequences

No type checking, and rule sets change between releases, so the version is pinned in uv.lock.
