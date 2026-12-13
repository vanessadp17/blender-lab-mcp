# Agent rules

MCP server that drives Blender to build true-scale scenes and render them through real-device camera profiles. Read CONTRIBUTING.md for the git workflow and docs/adr/ for decisions and their reasons.

## Commands

- `uv sync` installs the environment. `uv sync --group bpy` adds the bpy module; a later plain `uv sync` removes it again.
- `uv run pytest -m unit` fast loop. `uv run pytest` runs everything available.
- `uv run ruff check`, `uv run ruff format`, `uv run basedpyright` and `uv run lizard src scripts -C 15 -T nloc=60 -w` must be clean before committing.
- `uv run pytest -m unit --cov --cov-report=term-missing` shows uncovered lines. Changed lines must be fully covered: `uv run coverage xml`, then `uv run diff-cover coverage.xml --compare-branch=origin/dev --fail-under=100`.
- Repository tools run as modules: `uv run python -m scripts.release`, `scripts.adr`, `scripts.check_conventions`, `scripts.check_text`.

## Working loop

1. Write the failing test first, run it, and show that it fails for the right reason.
2. Write the smallest code that passes it.
3. Run lint, types, lizard and the unit tests with coverage. Refactor with the tests green.
4. One atomic commit per concern. Every commit passes the tests on its own.

## Rules

- Commits and pull requests: Angular format, no body, no ADR references. See CONTRIBUTING.md.
- Never sign as author or co-author of anything. No attribution lines.
- No emojis and no invisible characters anywhere. When writing a non-ASCII character in code or tests, use 8 digit escapes such as `\U0000200b`; shorter `\u` escapes can be decoded into literal characters by tooling.
- Never lower a threshold or add `# noqa`, `# pragma: no cover` or `# type: ignore` without a one-line reason on the same line. Prefer fixing the code.
- Comment only when absolutely necessary: one line, why not what. No docstrings that restate the name, no commented-out code.
- Record every decision as an ADR in the same change. After the commit lands on dev, run `scripts.adr mark` to paste its hash.
- Work on a branch in your own git worktree, not the main checkout. See CONTRIBUTING.md.
- Never bypass hooks (`--no-verify`) and never force-push `main` or `dev`.

## Design constraints

- Dimensions cross the API in millimetres. Blender works in metres by default, so convert at the boundary and read sizes back to verify scale.
- Code that runs inside Blender lives in `src/syren/blender_side/`. It may import only the standard library and `bpy`. It is sent to Blender as source with `bridge.snippets.build_call`, so it must be self-contained in one module.
- The same blender-side code is tested in process (`tests/bpy`) and through the socket (`tests/integration`).
- The Blender Lab add-on in `src/syren/vendor/` is pinned. Its protocol is internal to that project, so integration tests guard it.
- The package supports Python 3.11 to 3.14. Blender and bpy 5.3 run Python 3.13, so that is the development version and the only one for `tests/bpy`.
