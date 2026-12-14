# 0096. Unknown arguments are refused

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [30263f6](https://github.com/vanessadp17/syren/commit/30263f6f0c099d074739a147b2dcf74bbe44954b), [7279507](https://github.com/vanessadp17/syren/commit/7279507a5482d7e3a0dda0240ca15337183d8457)

## Context

FastMCP drops an argument that a tool does not have and runs the call without it. Since optics and aim became one argument each (0089), `edit_camera(location_mm=..., focal_length_mm=50)` would move the camera, keep its lens and report success. A misspelled argument of any other tool is lost in the same way.

## Decision

The server compares the arguments of each call with those in the schema of the tool, before the tool runs. An argument that is not there is an error that names it and lists the ones the tool takes. This holds for every tool, because they all go through the same method of the server.

A check in the camera tools alone was rejected, because the loss is the same everywhere. Changing the argument models that FastMCP builds was rejected, because they are internal to it.

## Consequences

Calls in the old form fail with the new names in the message. A client that adds arguments of its own to a call is refused, where it was accepted before.
