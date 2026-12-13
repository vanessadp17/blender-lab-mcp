# 0068. What syren doctor checks

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [494e69c](https://github.com/vanessadp17/syren/commit/494e69c5f162bc39fc49544792468de642658e04), [c512665](https://github.com/vanessadp17/syren/commit/c512665df443bcbf74ce62cc400411945a4168c5)

## Context

When syren cannot reach Blender, the cause can be Blender itself, the add-on, a setting or another program on the port. `syren setup` (0052) repairs some of these, but it also changes things, and it does not look at the connection.

## Decision

`syren doctor` only reads. It checks, in this order:

1. The packaged add-on matches its checksum (0016).
2. Blender is found and is 5.3 or later.
3. The add-on in that Blender is the pinned version and is enabled.
4. The open Blender answers on the configured host and port, and is 5.3 or later too, because it can be another one than the Blender that was found.

A failed check does not stop the others, unless they need its result. Each failure prints its fix below it, and the command then ends with exit code 1.

Online access that is off is a warning and not a failure, because Blender also listens when it was started with `--online-mode`.

## Consequences

One run shows every problem. Doctor fails while Blender is closed, because without it syren cannot work. The files of the installed add-on are not compared with the zip, only its version is.
