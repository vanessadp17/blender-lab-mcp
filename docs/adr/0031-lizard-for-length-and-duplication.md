# 0031. Lizard for length and duplication

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

Ruff limits complexity and statements per function but cannot report lines of code per function or duplicated blocks. Lizard counts boolean operators in complexity, so it is stricter than the Ruff measure.

## Decision

Run lizard over src and scripts in lint and in the pre-push hook with a complexity limit of 15 and a limit of 60 lines of code per function, and print the duplicate report in CI. The limit counts code lines only, so docstrings and blank lines do not count.

## Consequences

Lizard cannot fail on duplicates, so the duplicate rate is only read by people. Two complexity measures exist and the stricter one wins.
