# 0031. Lizard for length and duplication

- Status: Accepted
- Date: 2026-12-08
- Implemented: Yes
- Commits: [8fa08bd](https://github.com/vanessadp17/blender-lab-mcp/commit/8fa08bd470d3eb0c3c4bd4ed6d6a25153c77cab8), [21bb9c9](https://github.com/vanessadp17/blender-lab-mcp/commit/21bb9c9ba8b3df0d2adeaff5e1429c12cb7c6280), [853cfeb](https://github.com/vanessadp17/blender-lab-mcp/commit/853cfeb2aed5c83fb99d766119534725f7d5b20e), [b71845a](https://github.com/vanessadp17/blender-lab-mcp/commit/b71845a2ae40e47cc141d56cc802c59072b3f9f2)

## Context

Ruff limits complexity and statements per function but cannot report lines of code per function or duplicated blocks. Lizard counts boolean operators in complexity, so it is stricter than the Ruff measure.

## Decision

Run lizard over src and scripts in lint and in the pre-push hook with a complexity limit of 15 and a limit of 60 lines of code per function, and print the duplicate report in CI. The limit counts code lines only, so docstrings and blank lines do not count.

## Consequences

Lizard cannot fail on duplicates, so the duplicate rate is only read by people. Two complexity measures exist and the stricter one wins.
