# 0003. uv for environments and the lockfile

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

The project needs a reproducible environment, optional heavy dependency groups, and fast CI installs.

## Decision

Use uv for the interpreter, virtual environment, uv.lock and running commands. CI installs with uv sync --locked.

## Consequences

A younger ecosystem than pip or poetry; dependency groups are a newer standard that some editors lag behind on.
