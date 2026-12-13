# 0001. Record decisions as ADRs and changes in a changelog

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [3bb8196](https://github.com/vanessadp17/blender-lab-mcp/commit/3bb8196cca866784bc660fd69216611bd7a97c2f), [2cac027](https://github.com/vanessadp17/blender-lab-mcp/commit/2cac027fbea50b603d9c3f884008c168609873ae), [5f7c1d6](https://github.com/vanessadp17/blender-lab-mcp/commit/5f7c1d6788a75eb6feaebc16b950543ac0ec68a9)

## Context

Choices made while building with AI agents are easy to lose, and the reasons behind them matter more than the choices.

## Decision

Each decision is one file in docs/adr/ with Status, Date, Implemented and Commits fields. CHANGELOG.md is generated at release from Angular commits, and every entry carries its commit hash. Implemented is No, Partial or Yes, and Yes or Partial lists the hashes of the commits that did the work. A replaced decision is marked Superseded by, never deleted. A decision with points that still wait for confirmation is marked Partly accepted and lists them under Not confirmed yet. Commit messages never mention ADRs; hashes are pasted into the ADR after the commit lands on dev.

## Consequences

Needs discipline. An ADR can only be marked after its commit lands on dev, because rebase-merge changes hashes, so marking is a follow-up commit.
