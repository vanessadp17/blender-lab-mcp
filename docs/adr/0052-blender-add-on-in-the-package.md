# 0052. Blender add-on in the package

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [b43b1cb](https://github.com/vanessadp17/blender-lab-mcp/commit/b43b1cbc8a709085bf6583292eb07eea5f8dd540), [37aaab1](https://github.com/vanessadp17/blender-lab-mcp/commit/37aaab1146d5777090983c09b3b37965f08d1a7c), [02c000e](https://github.com/vanessadp17/blender-lab-mcp/commit/02c000eca5a6fcdf98e591650c37999036bdf338), [aa72d39](https://github.com/vanessadp17/blender-lab-mcp/commit/aa72d3976c0d18d66c0c8208f7fb25070d252942)

## Context

blab cannot reach Blender without the Blender Lab add-on. The zip is in `vendor/` (0016), which is not part of the package, so someone who installs blab has to find the file in the repository and type a long Blender command. They also have to know that the project and output folders can be changed and how an AI client starts the server.

## Decision

The zip, its checksum and its licence notice move from `vendor/` into the package, unmodified and still pinned. CI and the tests install it from there.

A new command, `blab setup`, gets a machine ready. It finds Blender, checks the zip against its checksum, installs the add-on with Blender's own `extension install-file`, offers to change the project and output folders (0041, 0042, 0045) and prints how to register `blab serve` with an AI client. It can be run again at any time, for example after an upgrade that brings a newer add-on.

Blender is looked for in a new `blender_bin` setting, then on the path, then in the usual install folders of each system. `blab doctor` and `blab render` (0053) use the same search. When nothing is found, the error says how to set `blender_bin`.

Online access stays the user's choice. The add-on needs it to listen, so `blab setup` says where to turn it on and does not change it.

## Consequences

Installing takes two commands, `uv tool install blender-lab` and `blab setup`. The package carries a file under GPL-3.0-or-later beside our own code, so the project needs a licence of its own before the first public release. An upgrade of blab does not upgrade the add-on inside Blender until `blab setup` runs again. The usual install folders have to be kept up to date for three systems.
