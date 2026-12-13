# 0072. Instructions for each system

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [d381362](https://github.com/vanessadp17/syren/commit/d3813628a1c2c19fd3f59a4432b4dd19c2039eef), [8ab6f65](https://github.com/vanessadp17/syren/commit/8ab6f6536e76d5da4198d525c94cd5c3c7010547)

## Context

Syren runs on Windows, macOS and Linux, but setup and the README explained things in one way for all of them. Someone without Blender, or with one in an unusual place, had to find out the install command and the path of the program for their own system. A Blender from Flatpak was not found, because its program has another name.

## Decision

Setup and doctor only show what fits the system they run on: one command that installs Blender, with winget, Homebrew or snap, and one example of the path for `blender_bin`. The download page is always named too, because not everyone has that package manager.

The README has an install block for each system, with the same commands. It recommends uv over pip, because many Linux distributions and Homebrew refuse pip outside a virtual environment.

On Linux, Blender is also looked for where Flatpak puts its programs. A Blender in another usual place goes first, because its folder names the version.

## Consequences

All three package managers had Blender 5.3 when this was written. One that falls behind would install a Blender that is too old, which setup then reports. The snap is for x86-64 only. CI runs on Linux only, so the messages for the others are tested but not seen there, and a Blender from Flatpak has not been tried.
