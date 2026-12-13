# 0071. syren mcp serve

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [d744ae3](https://github.com/vanessadp17/syren/commit/d744ae3b60a281dce54931e591fa842a12e85328), [dc610a6](https://github.com/vanessadp17/syren/commit/dc610a65661f96dcd9656ad786fdb09e0e51d9ee)

## Context

`syren serve` starts the MCP server for one AI client. Syren has other commands now, and a network server for programs is planned, so a plain `serve` does not say what it serves. Started by hand it also prints nothing while it waits for a client, which looks like a fault.

## Decision

The command is `syren mcp serve`, and `syren serve` is removed. There is no alias, because syren has been public for a day and two names would have to be explained.

A client that was registered before still runs the removed command. Setup keeps a registration that already exists (0065), so it would report success for one that no longer starts. It therefore replaces a registration whose arguments are exactly those that setup used to write. One that also holds environment variables is not changed, and setup says what to correct.

When a person starts the server in a terminal, it says on stderr that it waits for an AI client. Stdout stays free for the protocol.

## Consequences

Everyone who registered 0.5.0 or 0.5.1 has to run `syren setup` again, or change the command in their client. Clients other than Claude Code always have to be changed by hand. Setup reads the text that `claude mcp get` prints, so a change there would leave an old registration in place.
