# 0013. Typer for the CLI

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

The CLI is small (serve, version) and should stay easy to test.

## Decision

Use Typer instead of argparse. Commands are defined by type hints and tested with CliRunner.

## Consequences

An extra dependency (click) and no built-in mutually exclusive groups.
