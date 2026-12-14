# 0078. Blender tiers by changed files

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [2dcbacb](https://github.com/vanessadp17/syren/commit/2dcbacb97c6e5d252837cad9a5db01acf3812f7b)

## Context

The bpy and integration tiers (0006) ran only on pull requests to main. Changed blender_side lines were never held to full coverage: pull requests to dev left them out, and release pull requests skip that check (0028). A break showed up at release time. Running every tier on every change was proposed and dropped, because most changes do not touch Blender. Issue #27 asked for a run when a pull request has the label `area:blender`, but labels are put on issues and not on pull requests, and a label added later starts CI again for any label.

## Decision

A `tiers` job decides from the changed files. A pull request to dev runs the bpy and integration tiers when it changes the code that runs inside Blender, the bridge, the add-on and its setup, the tests of those tiers, the CI workflows and actions, or `uv.lock`, which pins bpy. The list is in `_tiers.yml`. Pull requests to main always run every tier.

When the tiers run, the floor and the check of changed lines both include blender_side. The job fails when a path in the list no longer exists, so a renamed folder cannot turn the tiers off without a sign.

## Consequences

Nobody has to remember a label. These pull requests use two more jobs of about a minute each.

Only the bpy tier counts for coverage of blender_side, because the integration tier runs that code in a separate Blender process. CI has no GPU, so the code that picks one is tested there with made-up devices. Whether a real GPU renders is only tested on a developer machine, by the tests with the gpu marker (0026).

A change outside the list can still break an integration test, for example in the MCP tools, and is found at release time. So is a commit pushed straight to dev.
