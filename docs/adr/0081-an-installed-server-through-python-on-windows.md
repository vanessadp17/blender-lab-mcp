# 0081. An installed server through python on Windows

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [eba0c67](https://github.com/vanessadp17/syren/commit/eba0c67606966401d8bf87a8242f111a890a1f5f)

## Context

`syren setup` registered an installed syren as `syren mcp serve`. On Windows a running `syren.exe` is locked, as it was in a checkout (0079). An upgrade while an AI client was open then went wrong. uv upgraded syren but ended with an error. pip moved the old package away, failed on the locked file and did not put the package back, so syren could not start any more.

## Decision

On Windows `syren setup` registers the full path of the Python that syren is installed in, followed by `-m syren mcp serve`. It does so when the `syren` on the path is the one that runs setup, or when there is none. A temporary syren is still registered through `uvx`, and one that is installed elsewhere by its name. macOS and Linux keep `syren mcp serve`, because they do not lock a running program.

Setup replaces a registration of `syren mcp serve` on Windows, and one whose Python is gone. A registration with settings of the user's own is kept, and setup says so when it can no longer start.

## Consequences

syren can be upgraded with uv or pip while a client is open. The server keeps running the old version until the client starts it again.

The registration holds a path, so it stops working when that Python is moved or removed, until setup runs again. People who registered before this have to close their client for one more upgrade and then run `syren setup`. In other clients they change the command themselves.

Moving `syren.exe` aside while it runs was tried, and Windows refuses it.
