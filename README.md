# blender-lab-mcp

An MCP server that lets an AI build true-scale scenes in Blender and render them through virtual cameras modelled on real devices, with camera pose and lens data saved beside every image.

Status: foundation only. The server can check its connection to Blender and run code in it. Scene building, device cameras and dataset output come next.

## How it fits together

    AI client  <-- MCP over stdio -->  blab serve  <-- TCP socket -->  Blender (Blender Lab add-on)

The AI talks to one MCP server. It reaches Blender through the Blender Lab add-on, which is vendored in `vendor/blender-lab-mcp/`. Decisions and their reasons are in `docs/adr/`.

## Setup

Requirements: [uv](https://docs.astral.sh/uv/), Blender 5.3.

    uv sync
    uv run pre-commit install
    blender --background --command extension install-file -r user_default -e vendor/blender-lab-mcp/mcp-1.0.3.zip

Enable online access in Blender, then start Blender normally. The add-on listens on localhost:9876 and starts by itself. Headless:

    blender --background --online-mode --command blender_mcp

## Use

    uv run blab version
    uv run blab serve

`.mcp.json` registers the server for Claude Code in this folder.

## Directories

- `assets/` inputs the server may read
- `out/` renders and metadata (not committed)
- `src/blender_lab/` the package
- `scripts/` repository tooling (conventions, text hygiene, ADRs, releases)
- `tests/` unit, bpy, integration and live tiers

## Tests

    uv run pytest                      # unit, plus bpy and integration when available
    uv run pytest -m unit              # fast loop
    uv sync --group bpy                # install the bpy module for the bpy tier
    uv run pytest -m live              # needs a running GUI Blender

Contributing rules are in CONTRIBUTING.md.
