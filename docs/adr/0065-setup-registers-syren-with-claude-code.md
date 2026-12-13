# 0065. Setup registers syren with Claude Code

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [aa72d39](https://github.com/vanessadp17/blender-lab-mcp/commit/aa72d3976c0d18d66c0c8208f7fb25070d252942)

## Context

`syren setup` was to print how an AI client starts the server (0052). That leaves one command to copy, and setup already knows whether Claude Code is on the machine.

## Decision

When `claude` is on the path, setup offers to run `claude mcp add --scope user syren -- syren serve`. The user scope makes syren available in every folder. It is never done without consent: setup asks, or `--register` says yes and `--no-register` says no. Without a terminal and without a flag it is not done.

Claude Code starts the server later and from any folder, so the command must still exist then. When syren only runs from a temporary or project environment, as with `uvx syren setup`, the registered command is `uvx syren serve`.

A registration named syren that already exists is kept as it is and counts as done. When the command fails, setup still succeeds and prints the command instead.

Other clients keep their own config files in their own formats, so for them setup prints the command and its arguments.

Each step of setup is drawn with a sign and joined to the next by a line. Without a terminal, or when its encoding does not have the signs, the same steps are plain lines that start with `ok`, `!` or `failed`.

## Consequences

With Claude Code, nothing has to be copied. Setup depends on how `claude mcp add` names an existing registration, so a change there would show as a failure with the command to run. A registration made by hand with other arguments is not corrected.
