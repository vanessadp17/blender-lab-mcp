# Contributing

## Setup

    uv sync
    uv run pre-commit install

The hooks format and lint on commit, check commit messages, and run lint, types and unit tests on push. CI repeats every check.

On Windows, `uv sync` and `uv run` fail with `failed to remove file ... syren.exe` (os error 32) when syren has to be reinstalled while a server started as `syren mcp serve` runs from the same checkout. Stop that server and sync again. The server in `.mcp.json` does not cause this, because it runs through `python`.

## Picking up work

Planned work is in [GitHub issues](https://github.com/vanessadp17/syren/issues) and on the [project board](https://github.com/users/vanessadp17/projects/2), nested as feature, sub-feature and task. A leaf issue is one pull request.

| Label | Meaning |
|---|---|
| `priority:P0` | Now. Unblocks parallel work or fixes a stale foundation. |
| `priority:P1` | Next. Serves the core goal, a labelled dataset from true-scale renders. |
| `priority:P2` | Later. Useful, not on the critical path. |
| `priority:P3` | Someday. Needs data, an ADR or a decision first. |
| `area:<scope>` | The code area, matching the commit scopes. |
| `needs-adr` | Write and accept the ADR before any code. |
| `blocked` | Waits on the issue named in "Depends on". |

1. Take the lowest priority number among leaf issues that have no assignee, are not `blocked`, and whose "Depends on" issues are closed.
2. Check its "Touches" line against issues already in progress. Prefer one that touches different files.
3. Assign yourself. That is the claim; unassign if you stop.
4. Work in a worktree on a branch named `<type>/<issue>-<kebab-description>`, for example `feat/47-list-objects`.
5. End the pull request body with `Closes #<issue>`. A feature closes once all its sub-issues are closed.
6. When picking up a P2 or P3 checklist item, open it as a sub-issue with the Task form first.

## Branches

- `main` holds releases only. `dev` is the default branch where work integrates. Neither can be deleted or force-pushed.
- One branch per pull request, named `<type>/<kebab-description>`, for example `feat/camera-profiles`, with the issue number first when there is one.
- Branch from an up to date `dev`. Rebase onto `dev`; never merge `dev` into a branch. Use `--force-with-lease` only on your own branch.

## Parallel agents

Each coding agent session works in its own worktree, never in the main checkout, which stays on `dev`:

    git fetch
    git worktree add ../syren.worktrees/feat-camera-profiles -b feat/camera-profiles origin/dev
    cd ../syren.worktrees/feat-camera-profiles && uv sync

Remove it with `git worktree remove <path>` once the branch is merged. Only one session at a time runs `tests/live`, because it drives your running GUI Blender.

## Commits

Angular format, no body:

    <type>(<scope>): <subject>

- Types: feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert.
- Scopes: mcp, bridge, blender, scene, camera, dataset, assets, cli, config, ci, deps, deps-dev, release, adr.
- Subject: imperative, lowercase start, no full stop, header at most 72 characters.
- A body is allowed only for breaking changes (`!` after the scope).
- Every commit must pass the tests on its own. Tests land with the code or just before it.
- No AI attribution of any kind: no Co-Authored-By, no "Generated with".
- No emojis and no invisible characters, in files, commits or pull requests.
- Comment only when absolutely necessary: one line, explaining why, never what.

## Working on dev

One simple commit can go straight to `dev`. Anything larger goes on a branch with a pull request, merged with rebase-merge so each commit stays on `dev`.

A pull request into `dev` has an Angular title and a body with one short bullet per commit, followed by `Closes #<issue>` when it implements one.

## Decisions and changes

- Every decision is an ADR in `docs/adr/` with its reason. Write it in the same pull request or commit that acts on it.
- Commit messages never mention ADRs. After the implementing commits land on `dev`, record them:

      git fetch
      uv run python -m scripts.adr mark 0011 --implemented Yes --commit <hash> --commit <hash>

  Commit the result as `docs(adr): mark 0011 implemented`. Use `Partial` while only some of the work is in.
- `CHANGELOG.md` is generated at release time and links every entry to its commit.

## Releases

Every pull request from `dev` to `main` is a release.

1. On `dev`: `uv run python -m scripts.release prepare` computes the next MAJOR.MINOR.PATCH from the commits since the last tag, updates `pyproject.toml`, `uv.lock` and `CHANGELOG.md`, and prints the pull request title and body. Use `--dry-run` to preview `--major` to force a major bump, and `--patch` to force a patch when the release only finishes something the last one should have included.
2. Commit the result directly to `dev` as `chore(release): vX.Y.Z`.
3. Open the pull request from `dev` to `main` with that title and the printed changelog as the body.
4. CI runs the full suite. Merge with a merge commit. The release workflow builds the package, tests it once installed, tags `vX.Y.Z` and publishes the GitHub release.
5. Approve the `pypi` deployment on the run in the Actions tab. The same package is then uploaded to PyPI, where a version can never be replaced.

Bumps: `feat` raises MINOR, a breaking change raises MAJOR (MINOR while on 0.x), everything else, including dependency updates, raises PATCH.

## Tests

Tests are written first. Write the failing test, run it and see it fail, then write the code.

- `tests/unit`: pure Python, no Blender. The fast loop.
- `tests/bpy`: the `bpy` module in process. Needs `uv sync --group bpy`.
- `tests/integration`: a real headless Blender with the Blender Lab add-on.
- `tests/live`: your running GUI Blender, local only.

CI runs unit tests on every change, on Python 3.11 to 3.14, and all tiers on pull requests into `main`. A pull request into `dev` also runs the bpy and integration tiers when it changes the files listed in `.github/workflows/_tiers.yml`, such as `blender_side`.
