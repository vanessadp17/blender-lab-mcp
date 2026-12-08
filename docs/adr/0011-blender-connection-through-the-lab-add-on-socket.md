# 0011. Blender connection through the Lab add-on socket

- Status: Accepted
- Date: 2026-12-07
- Implemented: Partial
- Commits: [c4d3537](https://github.com/vanessadp17/blender-lab-mcp/commit/c4d3537bb3f0a4ee912e7e4ee64f4f8131ead199), [bf585e9](https://github.com/vanessadp17/blender-lab-mcp/commit/bf585e92e7acb96c64ff504d5604a8d2df04143c), [4492a72](https://github.com/vanessadp17/blender-lab-mcp/commit/4492a726c279f86c8f41a52e34531f9c5b20a9e4), [8579c9a](https://github.com/vanessadp17/blender-lab-mcp/commit/8579c9a324664ae5064a35913df9aa8e232952c9), [a5a710b](https://github.com/vanessadp17/blender-lab-mcp/commit/a5a710bc3119c745a70cf28a779b433000a7f5e8)

## Context

The AI should see one MCP server. The Blender Lab add-on already runs a small socket server inside Blender that accepts JSON code requests, and it also runs headless.

## Decision

Our MCP server talks to the Lab add-on over its TCP socket directly. We do not ship our own add-on. Typed tools send tested bpy snippets, and a generic execute tool is provided with our own guidance. Proxying selected Lab MCP tools is deferred.

## Consequences

The socket protocol is internal to the Lab project, so add-on 1.0.3 is pinned and covered by integration tests.
