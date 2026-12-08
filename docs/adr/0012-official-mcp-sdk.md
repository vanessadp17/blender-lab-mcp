# 0012. Official mcp SDK

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [8579c9a](https://github.com/vanessadp17/blender-lab-mcp/commit/8579c9a324664ae5064a35913df9aa8e232952c9)

## Context

A standard MCP server with an in-memory test client is enough for now.

## Decision

Use the official mcp package (FastMCP) pinned below 2.

## Consequences

No proxy support. Reconsider the fastmcp package when proxying the Lab MCP server.
