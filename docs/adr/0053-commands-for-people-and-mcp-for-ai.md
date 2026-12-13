# 0053. Commands for people and MCP for AI

- Status: Accepted
- Date: 2026-12-12
- Implemented: Partial
- Commits: [aa72d39](https://github.com/vanessadp17/blender-lab-mcp/commit/aa72d3976c0d18d66c0c8208f7fb25070d252942)

## Context

Rendering and device profiles can only be used through an AI client. Some of that work is short and repeated, and people want to do it from a terminal, as they do with `gh`. Other tools take many exact values over several steps, which suits a model and not a command line.

## Decision

blab is one install with two ways in: commands for people, and `blab serve` for AI clients. Both call the same plain functions, and neither needs the other.

| | What |
|---|---|
| Both | connection status, rendering, listing profiles, making a profile from a photo |
| Commands only | `setup`, `doctor`, `config`, `dataset`, `batch` |
| MCP only | building and editing objects, placing cameras, running code in Blender |

Commands that set up, repair or run unattended are for people. A tool with many exact values stays in MCP, because Blender's own window is the better place to do that by hand. Logic that both sides need moves out of the MCP tool functions before the command is added, so there is never a second copy.

`blab render <file>` starts a hidden Blender on a free port with the file on its command line, renders through the same code as `render_camera`, and closes it. Scripts stored in the file do not run, and the file is never saved, as 0042 asks of render workers. `blab render` without a file uses the Blender that is already open.

Commands for people ask their questions as menus moved through with the arrow keys, with the chosen answer in green, and show a spinner during slow steps. questionary draws the menus and Rich, which Typer already installs, does the rest. Rich alone can only ask for a typed `y` or `n`, and a full-screen library such as Textual is more than a few questions need.

- Every question has a flag, for example `--yes` or `--projects-dir`. Without a terminal nothing is asked: a setting keeps its value, and a step that needs consent stops with an error that names its flag.
- Colour is never the only signal. Each result also starts with a word or sign, such as `ok` or `!`.
- `blab serve` uses none of this, because its standard output carries the MCP messages.

## Consequences

A scene can be rendered again without an AI client and without opening Blender. Each feature needs a decision on which side it belongs to. A hidden Blender takes some seconds to start, so many shots belong in one `blab batch` and not in many `blab render` calls. It renders the file on disk, so unsaved changes in an open Blender are not in the image. questionary is a new dependency and brings prompt_toolkit with it. Each question has to be tested twice, as a menu and as a flag.
