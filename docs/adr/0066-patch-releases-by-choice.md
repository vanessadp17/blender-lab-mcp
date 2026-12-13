# 0066. Patch releases by choice

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [41fc217](https://github.com/vanessadp17/syren/commit/41fc2174b903aa2ca25529ffad1d7a284843fc64)

## Context

The release script raises MINOR for any `feat` commit (0009). `syren setup` belonged with the packaging work in v0.5.0 but landed just after it, and is too small for a minor release of its own.

## Decision

`scripts.release prepare --patch` raises PATCH whatever the commits are. It is for finishing something the last release should have included. It cannot be combined with `--major`. The default bump stays as 0009 describes.

## Consequences

A patch release can list entries under Features. The script does not judge whether the flag fits, so the person making the release must not use it to hide a breaking change.
