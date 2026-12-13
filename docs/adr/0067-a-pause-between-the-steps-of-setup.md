# 0067. A pause between the steps of setup

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [a65964f](https://github.com/vanessadp17/syren/commit/a65964fca4c32cdfbd4c3617b22a8c2d4fc858ff)

## Context

Some steps of `syren setup` and `syren doctor` finish at once and others wait for Blender. Several steps then appear together, and the output jumps too fast to follow.

## Decision

Both commands wait half a second after the title and after each step, with a spinner where the next sign will be. The wait is on top of the time a step really takes, so the rhythm stays the same on a fast computer.

Plain output, as in a script or without a terminal, has no pauses.

## Consequences

A run of either command in a terminal takes about three seconds longer. Nobody is reading plain output as it appears, so scripts and CI stay as fast as before.
