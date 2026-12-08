# 0032. Strict typing for src

- Status: Accepted
- Date: 2026-12-08
- Implemented: Yes
- Commits: [9eeb03e](https://github.com/vanessadp17/blender-lab-mcp/commit/9eeb03ed3933f169dbfe815f946d7f258e049959)

## Context

Standard mode lets untyped parameters and partly unknown types through, which hides mistakes in the code that ships.

## Decision

Run basedpyright in strict mode on src/blender_lab. Tests and scripts stay in standard mode.

## Consequences

New code in src needs full annotations. Tests and scripts keep the faster, looser check.
