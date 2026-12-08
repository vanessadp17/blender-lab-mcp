# 0005. basedpyright for type checking

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [5a8825d](https://github.com/vanessadp17/blender-lab-mcp/commit/5a8825dd17f85c04d96e15159490dcd66e591503)

## Context

A type checker is the main safety net for code written by an agent.

## Decision

Use basedpyright in standard mode and move to strict later. fake-bpy-module supplies bpy stubs.

## Consequences

Strict mode is noisy, and bpy has no official stubs.
