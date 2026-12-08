# 0008. Git workflow

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Small, safe and readable history while working fast with agents.

## Decision

Branches main and dev, both protected from deletion and force-push, dev is the default. One branch per PR named type/kebab-desc. Angular commits with no body. One simple commit may go straight to dev; more needs a PR rebase-merged into dev. dev linear history. Only dev opens PRs into main, merged with a merge commit.

## Consequences

The rules need tooling to enforce them, provided by scripts/check_conventions.py and the rulesets in .github/rulesets.
