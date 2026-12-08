# 0005. basedpyright for type checking

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

A type checker is the main safety net for code written by an agent.

## Decision

Use basedpyright in standard mode and move to strict later. fake-bpy-module supplies bpy stubs.

## Consequences

Strict mode is noisy, and bpy has no official stubs.
