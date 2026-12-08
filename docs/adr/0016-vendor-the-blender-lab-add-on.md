# 0016. Vendor the Blender Lab add-on

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [3dec1c1](https://github.com/vanessadp17/blender-lab-mcp/commit/3dec1c18aafa6d219e0060b4744c9402f376fb5c)

## Context

The add-on is the only part that runs inside Blender, and CI integration tests need an exact version.

## Decision

Store mcp-1.0.3.zip in vendor/blender-lab-mcp/ with its SHA256, source URL and GPL-3.0-or-later notice. The add-on is always required. The Lab MCP server package is not used until the proxy phase, and is not on PyPI, so it would be installed from git.

## Consequences

Redistributes a GPL file, which is allowed with the notice kept.
