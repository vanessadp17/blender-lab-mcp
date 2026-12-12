# 0034. GitHub issues and a project board for planning

- Status: Accepted
- Date: 2026-12-08
- Implemented: Yes
- Commits: [7852809](https://github.com/vanessadp17/blender-lab-mcp/commit/7852809fb79ec4742501c756aea52d6f10e6d301), [7c50372](https://github.com/vanessadp17/blender-lab-mcp/commit/7c50372de107acec68a0c41ecfa21073341dbcdb), [45c2da2](https://github.com/vanessadp17/blender-lab-mcp/commit/45c2da23f8d73c631b27fc416e105c023e5d50f6)

## Context

Several people and agent sessions work in parallel. The only plan was a checklist in `docs/project_status.md` with no priorities, no owners and no way to tell which items touch the same files, so contributors could pick overlapping work and end up in long rebases.

## Decision

Planned work lives in GitHub issues, nested as feature, sub-feature and task with native sub-issues. A leaf issue is one pull request in one worktree. Priority is a `priority:P0` to `priority:P3` label and the code area an `area:<scope>` label matching the commit scopes; `needs-adr` and `blocked` mark issues that cannot start yet. Every issue states its ADR, the files it touches and what it depends on, so overlapping work is visible before it starts. Tasks under P2 and P3 sub-features stay as checklists until someone picks them up. The repository's project board holds only workflow status; priority stays in labels so there is one value to keep current. `docs/project_status.md` summarises and links the issues instead of repeating them.

## Consequences

Contributors claim work by assigning themselves, and the touches line shows which issues can run side by side. Issue forms keep new issues in the same shape. The status document gets shorter and cannot drift from the tracker. Board automations are configured in the GitHub web interface, not in the repository.
