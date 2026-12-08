# 0001. Record decisions as ADRs and changes in a changelog

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Choices made while building with AI agents are easy to lose, and the reasons behind them matter more than the choices.

## Decision

Each decision is one file in docs/adr/ with Status, Date, Implemented and Commits fields. CHANGELOG.md is generated at release from Angular commits, and every entry carries its commit hash. Implemented is No, Partial or Yes, and Yes or Partial lists the hashes of the commits that did the work. A replaced decision is marked Superseded by, never deleted. Commit messages never mention ADRs; hashes are pasted into the ADR after the commit lands on dev.

## Consequences

Needs discipline. An ADR can only be marked after its commit lands on dev, because rebase-merge changes hashes, so marking is a follow-up commit.
