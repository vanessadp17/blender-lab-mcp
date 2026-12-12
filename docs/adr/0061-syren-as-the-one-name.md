# 0061. Syren as the one name

- Status: Accepted
- Date: 2026-12-12
- Implemented: No
- Commits: none

## Context

The project was called `blender-lab`, its command `blab`, and its repository `blender-lab-mcp`. Blender Lab is also the name of the project whose add-on we depend on (0016), so the two were easy to confuse. The repository is now `syren`, and the package is about to be published on PyPI, where a project cannot be renamed.

## Decision

Everything of ours is called syren, before the first upload:

| | Before | Now |
|---|---|---|
| Package on PyPI | `blender-lab` | `syren` |
| Python import | `blender_lab` | `syren` |
| Command | `blab` | `syren` |
| Environment variables | `BLAB_` | `SYREN_` |
| Folder of the config file | `blender-lab` | `syren` |
| Default projects folder | `Documents/Blender Lab` | `Documents/Syren` |
| MCP server | `blender-lab` | `syren` |

The package and the command share one name so that `uvx syren` works.

Blender Lab now only means the add-on and the project it comes from, so `vendor/blender-lab-mcp/` keeps its name. Earlier records and the changelog are not rewritten: `blab` in them is the command now called `syren`, and their links redirect to the renamed repository.

Old names are not read and nothing is moved, because there is no public release yet.

## Consequences

Anyone with a checkout has to run `uv sync`, rename their `BLAB_` variables, move their config and projects folders, and register the MCP server again under its new name. Layout scripts that import `blender_lab` have to import `syren`. The old repository name must not be used again, or the redirects stop working.
