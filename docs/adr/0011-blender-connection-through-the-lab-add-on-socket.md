# 0011. Blender connection through the Lab add-on socket

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

The AI should see one MCP server. The Blender Lab add-on already runs a small socket server inside Blender that accepts JSON code requests, and it also runs headless.

## Decision

Our MCP server talks to the Lab add-on over its TCP socket directly. We do not ship our own add-on. Typed tools send tested bpy snippets, and a generic execute tool is provided with our own guidance. Proxying selected Lab MCP tools is deferred.

## Consequences

The socket protocol is internal to the Lab project, so add-on 1.0.3 is pinned and covered by integration tests.
