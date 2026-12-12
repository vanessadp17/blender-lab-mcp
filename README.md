# blender-lab-mcp

An MCP server that lets an AI build true-scale scenes in Blender and render them through virtual cameras modelled on real devices, with camera pose and lens data saved beside every image.

Status: early. The server can check its connection to Blender, run code in it, create, open and save projects, build true-size boxes and cylinders, add cameras aimed at a target with the real lens and aperture of a phone (device profiles, or your own made from a photo's EXIF), and render them to png or jpeg with a metadata file beside each image, and masks of the labelled objects. The phone's image look and dataset output come next.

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

Settings are kept for you in a config file. `BLAB_` environment variables, for example `BLAB_OUT_DIR`, override it:

    uv run blab config show
    uv run blab config set out_dir D:/Renders
    uv run blab config unset out_dir

Renders go to `out/` beside the config file unless `out_dir` says otherwise, for example `%LOCALAPPDATA%\blender-lab\out` on Windows. `blab config show` prints both paths. To keep using the `out/` folder of a checkout, set `out_dir` to it.

Projects are kept apart from renders, each in its own folder with a small manifest, by default `Documents/Blender Lab/<name>/<name>.blend`. To keep them somewhere else:

    uv run blab config set projects_dir D:/Scenes

## Directories

- `assets/` inputs the server may read; `assets/profiles/` holds device profiles and `assets/profiles/custom/` your own
- `<out_dir>/<project>/` renders and metadata as `0001.png` and `0001.json`, with `0001_mask.png` (label ids) and `0001_objects.png` (object ids) when objects have labels; outside the repository by default
- `src/blender_lab/` the package
- `scripts/` repository tooling (conventions, text hygiene, ADRs, releases)
- `tests/` unit, bpy, integration and live tiers

## Tests

    uv run pytest                      # unit, plus bpy and integration when available
    uv run pytest -m unit              # fast loop
    uv sync --group bpy                # install the bpy module for the bpy tier
    uv run pytest -m live              # needs a running GUI Blender

Contributing rules are in CONTRIBUTING.md.
