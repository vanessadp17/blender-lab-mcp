# 0079. The checkout server through python

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [21221d9](https://github.com/vanessadp17/syren/commit/21221d96e29fff9f3b0449f331c7c98d07929c49)

## Context

`.mcp.json` started the server of a checkout with `uv run syren mcp serve`. On Windows a program that runs cannot be deleted, so `.venv/Scripts/syren.exe` was locked for as long as an AI client was open. When the version in `pyproject.toml` changed, `uv sync` had to replace that file and failed with os error 32, and every `uv run` failed with it, because it syncs first. Issue #30 asked for a note that says to stop the client.

## Decision

`.mcp.json` starts the server with `uv run -m syren mcp serve`. That runs `python`, so `syren.exe` is free to be replaced. `src/syren/__main__.py` makes it possible. It calls the same `app` as the `syren` command and holds nothing else.

`syren` stays the command for people, in the README and in what `syren setup` registers.

## Consequences

`uv sync` works after a version change while a client is open. The server keeps running the old code until the client starts it again.

A server started by hand as `uv run syren mcp serve` still locks the file, so CONTRIBUTING says what to do. An installed syren is registered as `syren mcp serve` and is not changed by this.

`uv run --no-sync` was rejected, because the server could then start with old dependencies.
