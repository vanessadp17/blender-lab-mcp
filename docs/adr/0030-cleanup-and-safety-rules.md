# 0030. Cleanup and safety rules

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

Return and loop patterns, naming and risky calls are cheap for Ruff to flag and were unchecked. The code already followed most of them.

## Decision

Add RET, PERF, C4, N, S and TRY to Ruff. TRY003 stays off because short messages on built-in exceptions are the norm here. Tests may use assert, exec and subprocess. Scripts may call git by name. BlenderUnavailable keeps its name, which is part of the bridge API.

## Consequences

New subprocess calls and shell-outs outside scripts need a fix or a recorded exception.
