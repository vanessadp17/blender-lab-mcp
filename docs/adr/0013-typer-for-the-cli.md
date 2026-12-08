# 0013. Typer for the CLI

- Status: Accepted
- Date: 2026-12-07
- Implemented: Yes
- Commits: [b47d5ed](https://github.com/vanessadp17/blender-lab-mcp/commit/b47d5ed201738382a465f71bf425629624381fea)

## Context

The CLI is small (serve, version) and should stay easy to test.

## Decision

Use Typer instead of argparse. Commands are defined by type hints and tested with CliRunner.

## Consequences

An extra dependency (click) and no built-in mutually exclusive groups.
