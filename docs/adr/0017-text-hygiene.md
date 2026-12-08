# 0017. Text hygiene

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Invisible characters can hide code changes and break diffs, and emojis add noise.

## Decision

No invisible characters or emojis in tracked files, commit messages, PR titles or PR bodies. scripts/check_text.py enforces it in the pre-commit hook and CI. vendor/ and binary files are excluded.

## Consequences

A small checker to maintain.
