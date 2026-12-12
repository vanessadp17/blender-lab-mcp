# 0045. Output beside the config file

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [eee8842](https://github.com/vanessadp17/blender-lab-mcp/commit/eee8842fc14bed1bccba03fb590c2d530cf6c6e8)

## Context

Renders went to `out/` in the repository, found from where the package is. That suits a developer in a checkout, but an installed package sits inside a Python environment, where output would be hidden among libraries and lost with the next upgrade. Projects already have a default of their own outside the repository (0042), and every folder can be changed once in the user's config file (0041).

## Decision

`out_dir` defaults to `out/` in the folder that holds `config.json`, for example `%LOCALAPPDATA%\blender-lab\out` on Windows and `~/.config/blender-lab/out` on Linux. It no longer depends on `root`. Renders and datasets share it, as `out/<project>/`. It is changed like any other setting, with `blab config set out_dir <folder>` or `BLAB_OUT_DIR`.

## Consequences

Everything the tool keeps for a user without being told where is in one place. Renders made before this stay in the repository's `out/` and are not moved; whoever wants to keep using that folder sets `out_dir` to it. The folder is hidden by default on Windows and Linux, so tools and commands report full paths. Renders can grow large, and a user with a small system disk has to change the setting.
