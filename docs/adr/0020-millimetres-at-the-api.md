# 0020. Millimetres at the API

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Real objects and device optics are specified in millimetres, while Blender works in metres by default. A silent unit mix-up makes objects ten or a thousand times too large or small.

## Decision

Every tool takes and returns lengths in millimetres. Blender-side code converts at the boundary using the scene's scale_length, and reports sizes back in millimetres from the live objects. The host compares the reported size with the request and fails the tool call on a mismatch.

## Consequences

Callers never see Blender units. A scene with a non-default scale_length still gives correct sizes, at the cost of one conversion factor in every blender-side function.
