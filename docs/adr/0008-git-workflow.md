# 0008. Git workflow

- Status: Accepted
- Date: 2026-12-07
- Implemented: Partial
- Commits: [df37099](https://github.com/vanessadp17/blender-lab-mcp/commit/df37099266dd3beab2728429c942c7e85a3aee2c), [f505693](https://github.com/vanessadp17/blender-lab-mcp/commit/f505693c3e9f74795b5230ec0db300bfd3e33be3), [9f342ae](https://github.com/vanessadp17/blender-lab-mcp/commit/9f342ae0e948d771d8bb4e435e5979b099d6dbee)

## Context

Small, safe and readable history while working fast with agents.

## Decision

Branches main and dev, both protected from deletion and force-push, dev is the default. One branch per PR named type/kebab-desc. Angular commits with no body. One simple commit may go straight to dev; more needs a PR rebase-merged into dev. dev linear history. Only dev opens PRs into main, merged with a merge commit.

## Consequences

The rules need tooling to enforce them, provided by scripts/check_conventions.py and the rulesets in .github/rulesets.
