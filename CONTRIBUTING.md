# Contributing

## Setup

    uv sync
    uv run pre-commit install

The hooks format and lint on commit, check commit messages, and run lint, types and unit tests on push. CI repeats every check.

## Branches

- `main` holds releases only. `dev` is the default branch where work integrates. Neither can be deleted or force-pushed.
- One branch per pull request, named `<type>/<kebab-description>`, for example `feat/camera-profiles`.
- Branch from an up to date `dev`. Rebase onto `dev`; never merge `dev` into a branch. Use `--force-with-lease` only on your own branch.

## Parallel agents

Each coding agent session works in its own worktree, never in the main checkout, which stays on `dev`:

    git fetch
    git worktree add ../blender-lab-mcp.worktrees/feat-camera-profiles -b feat/camera-profiles origin/dev
    cd ../blender-lab-mcp.worktrees/feat-camera-profiles && uv sync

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

A pull request into `dev` has an Angular title and a body with one short bullet per commit.

## Decisions and changes

- Every decision is an ADR in `docs/adr/` with its reason. Write it in the same pull request or commit that acts on it.
- Commit messages never mention ADRs. After the implementing commits land on `dev`, record them:

      git fetch
      uv run python -m scripts.adr mark 0011 --implemented Yes --commit <hash> --commit <hash>

  Commit the result as `docs(adr): mark 0011 implemented`. Use `Partial` while only some of the work is in.
- `CHANGELOG.md` is generated at release time and links every entry to its commit.

## Releases

Every pull request from `dev` to `main` is a release.

1. On `dev`: `uv run python -m scripts.release prepare` computes the next MAJOR.MINOR.PATCH from the commits since the last tag, updates `pyproject.toml`, `uv.lock` and `CHANGELOG.md`, and prints the pull request title and body. Use `--dry-run` to preview and `--major` to force a major bump.
2. Commit the result directly to `dev` as `chore(release): vX.Y.Z`.
3. Open the pull request from `dev` to `main` with that title and the printed changelog as the body.
4. CI runs the full suite. Merge with a merge commit. The release workflow tags `vX.Y.Z` and publishes the GitHub release.

Bumps: `feat` raises MINOR, a breaking change raises MAJOR (MINOR while on 0.x), everything else, including dependency updates, raises PATCH.

## Tests

Tests are written first. Write the failing test, run it and see it fail, then write the code.

- `tests/unit`: pure Python, no Blender. The fast loop.
- `tests/bpy`: the `bpy` module in process. Needs `uv sync --group bpy`.
- `tests/integration`: a real headless Blender with the Blender Lab add-on.
- `tests/live`: your running GUI Blender, local only.

CI runs unit tests on every change, and all tiers on pull requests into `main`.
