# 0031. Lizard for length and duplication

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

Ruff limits complexity and statements per function but cannot report function length in lines or duplicated blocks. Lizard counts boolean operators in complexity, so it is stricter than the Ruff measure.

## Decision

Run lizard over src and scripts in lint and in the pre-push hook with a complexity limit of 15 and a length limit of 100 lines, and print the duplicate report in CI. Docstrings count toward length, so the limit is looser than the statement limit.

## Consequences

Lizard cannot fail on duplicates, so the duplicate rate is only read by people. Two complexity measures exist and the stricter one wins.
