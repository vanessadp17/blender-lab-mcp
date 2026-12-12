# 0041. User config file

- Status: Accepted
- Date: 2026-12-11
- Implemented: Yes
- Commits: [1003b06](https://github.com/vanessadp17/blender-lab-mcp/commit/1003b069f839d6c0a1e0e4eeb84f2a30378bf0aa), [3e2a6be](https://github.com/vanessadp17/blender-lab-mcp/commit/3e2a6be7ab253410b81971b8239be5b1be8b6b9b)

## Context

Settings came from environment variables only. The app will be installed and used from a terminal, and a person who wants projects or renders in another folder should say so once, as with `git config`, not in every shell and every MCP client entry.

## Decision

Settings are also read from `config.json` in the user's config folder, which platformdirs finds on each system, for example `%LOCALAPPDATA%\blender-lab` on Windows and `~/.config/blender-lab` on Linux. The order is arguments, environment variables, the file, then defaults, so a `BLAB_` variable still wins for one process. That lets several Blender instances share the file and differ only in their port.

The file is JSON because the standard library reads and writes it and device profiles already use it. TOML would need another dependency to write.

`blab config set`, `unset` and `show` edit and print it. A key and its value are checked against the settings before anything is written, and `set` warns when an environment variable overrides the value. A file that is not a JSON object is an error that names the file.

Every folder setting has `~` expanded and is made absolute, because Blender resolves relative paths from its own working directory.

## Consequences

Any setting can be kept, not only folders. A running server keeps its old settings until it restarts. Tests replace the config path with a temporary one, so they never read or write the developer's own file.
