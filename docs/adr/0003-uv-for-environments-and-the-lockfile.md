# 0003. uv for environments and the lockfile

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [4e319ba](https://github.com/vanessadp17/blender-lab-mcp/commit/4e319bac88546414bfad7f5b080723b8db574a48), [1b2ab79](https://github.com/vanessadp17/blender-lab-mcp/commit/1b2ab79e7d3588231fa9e9903e4e5502e112d900)

## Context

The project needs a reproducible environment, optional heavy dependency groups, and fast CI installs.

## Decision

Use uv for the interpreter, virtual environment, uv.lock and running commands. CI installs with uv sync --locked.

## Consequences

A younger ecosystem than pip or poetry; dependency groups are a newer standard that some editors lag behind on.
