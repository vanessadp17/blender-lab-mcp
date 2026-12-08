# 0010. Reusable CI workflows with optional sharding

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Quick iteration without losing safety: each check should be one understandable component.

## Decision

CI is built from composite actions (setup-env, setup-blender) and reusable workflows (lint, test, conventions, release-check) called from ci.yml. Tests run in parallel with xdist inside one job; the test workflow takes a shards input so splitting across machines is a one-line change once a tier passes about three minutes.

## Consequences

More files than a single workflow.
