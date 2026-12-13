# 0029. Extended Ruff rules

- Status: Accepted
- Date: 2026-12-08
- Implemented: Yes
- Commits: [3c659a7](https://github.com/vanessadp17/blender-lab-mcp/commit/3c659a7b8ac6ceb3329d9e828d6a15381d0ce127), [c35e2d2](https://github.com/vanessadp17/blender-lab-mcp/commit/c35e2d2132307f8f8aa55f2150f17fa0c50b95d7), [97d7a50](https://github.com/vanessadp17/blender-lab-mcp/commit/97d7a501674bb587de431d1c7af6d10a887df783), [610df26](https://github.com/vanessadp17/blender-lab-mcp/commit/610df265697df2e1285c24526c797b62dc722151)

## Context

The first rule set caught errors and style but not code smells. Long, branching functions and nameless numbers were growing unchecked.

## Decision

Add the complexity and Pylint rule families (C90, PL) to Ruff, with a McCabe limit of 10, at most 12 branches and 50 statements. Argument-count rules are off for mcp_server.py and blender_side, where the arguments are the tool and socket contract. Magic-value checks are off in tests.

This supersedes 0004.

## Consequences

Large functions must be split before they land. Raising a limit needs a new decision.
