# 0008. Git workflow

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [df37099](https://github.com/vanessadp17/blender-lab-mcp/commit/df37099266dd3beab2728429c942c7e85a3aee2c), [f505693](https://github.com/vanessadp17/blender-lab-mcp/commit/f505693c3e9f74795b5230ec0db300bfd3e33be3), [9f342ae](https://github.com/vanessadp17/blender-lab-mcp/commit/9f342ae0e948d771d8bb4e435e5979b099d6dbee), [322aba6](https://github.com/vanessadp17/blender-lab-mcp/commit/322aba6829d48a8c5b5cdd0af48b6788bc12ebd3)

## Context

Small, safe and readable history while working fast with agents.

## Decision

Branches main and dev, both protected from deletion and force-push, dev is the default. One branch per PR named type/kebab-desc. Angular commits with no body. One simple commit may go straight to dev; more needs a PR rebase-merged into dev. dev linear history. Only dev opens PRs into main, merged with a merge commit. Required status checks on main do not require the branch to be up to date, because main always holds a merge commit that the linear dev cannot contain.

## Consequences

The rules need tooling to enforce them, provided by scripts/check_conventions.py and the rulesets in .github/rulesets.
