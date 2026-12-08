# 0026. Run every test tier on dev changes

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

The bpy and integration tiers ran only on pull requests into main, so work that needs a real Blender, such as the camera aiming, was first exercised at release time. A failure there blocks a release and is far from the change that caused it.

## Decision

The bpy and integration jobs run on every pull request and on every push to dev, like the unit tier. Only release-check stays limited to pull requests into main. Required status checks on dev are left unchanged.

## Consequences

Pull requests take longer because each installs Blender and the bpy module. Blender regressions are found before they land on dev. The jobs do not block a merge into dev until they are added as required checks.
