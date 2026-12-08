# 0019. Worktrees for parallel agent work

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [df79a17](https://github.com/vanessadp17/blender-lab-mcp/commit/df79a17a6a10decc6a741bd8b1fe108accb168a1)

## Context

Several coding agents can work on the repository at once. Sharing one checkout lets them switch branches under each other, mix uncommitted changes, and corrupt each other's test runs.

## Decision

Each agent session that works on a branch does so in its own git worktree, created from an up to date `dev` in a sibling directory: `git worktree add ../blender-lab-mcp.worktrees/<type>-<kebab-description> -b <type>/<kebab-description> origin/dev`. Run `uv sync` there for a separate environment. Remove the worktree once its branch is merged. The main checkout stays on `dev`. The live tier drives the one running GUI Blender, so only one session runs it at a time.

## Consequences

Sessions cannot disturb each other's files, branches or environments. Hooks are shared because worktrees share `.git`. Integration tests already pick a free port per headless Blender, so they run in parallel safely. Each worktree costs disk space for its own `.venv`.
