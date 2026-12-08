# 0009. SemVer releases from dev to main

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Every merge into main should be a versioned, documented release.

## Decision

scripts/release.py reads Angular commits since the last tag and computes the next MAJOR.MINOR.PATCH. A breaking change bumps MAJOR (MINOR while on 0.x), feat bumps MINOR, everything else bumps PATCH. It updates pyproject.toml, uv.lock and CHANGELOG.md, then the release PR is titled chore(release): vX.Y.Z. release.yml tags and publishes after merge.

## Consequences

About 80 lines of our own code to maintain, covered by unit tests.
