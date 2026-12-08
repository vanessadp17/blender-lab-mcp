# 0010. Reusable CI workflows with optional sharding

- Status: Accepted
- Date: 2026-12-07
- Implemented: Partial
- Commits: [1b2ab79](https://github.com/vanessadp17/blender-lab-mcp/commit/1b2ab79e7d3588231fa9e9903e4e5502e112d900), [86be467](https://github.com/vanessadp17/blender-lab-mcp/commit/86be46761006ff7bdb45ecdfa9348b2356b7dc05), [cb5967c](https://github.com/vanessadp17/blender-lab-mcp/commit/cb5967c61c0ff115e6f7a5d46d429b65b2e6a92c)

## Context

Quick iteration without losing safety: each check should be one understandable component.

## Decision

CI is built from composite actions (setup-env, setup-blender) and reusable workflows (lint, test, conventions, release-check) called from ci.yml. Tests run in parallel with xdist inside one job; the test workflow takes a shards input so splitting across machines is a one-line change once a tier passes about three minutes.

## Consequences

More files than a single workflow.
