# 0017. Text hygiene

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [c6b155d](https://github.com/vanessadp17/blender-lab-mcp/commit/c6b155da8bd8f421f30e8f1646bd528235677bba), [58732fd](https://github.com/vanessadp17/blender-lab-mcp/commit/58732fd8feef5ac59a2e1a438a47f9b6d811ff16)

## Context

Invisible characters can hide code changes and break diffs, and emojis add noise.

## Decision

No invisible characters or emojis in tracked files, commit messages, PR titles or PR bodies. scripts/check_text.py enforces it in the pre-commit hook and CI. vendor/ and binary files are excluded.

## Consequences

A small checker to maintain.
