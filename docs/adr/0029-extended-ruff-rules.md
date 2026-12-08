# 0029. Extended Ruff rules

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

The first rule set caught errors and style but not code smells. Long, branching functions and nameless numbers were growing unchecked.

## Decision

Add the complexity and Pylint rule families (C90, PL) to Ruff, with a McCabe limit of 10, at most 12 branches and 50 statements. Argument-count rules are off for mcp_server.py and blender_side, where the arguments are the tool and socket contract. Magic-value checks are off in tests.

## Consequences

Large functions must be split before they land. Raising a limit needs a new decision.
