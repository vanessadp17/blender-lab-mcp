# 0024. Labels as custom properties

- Status: Accepted
- Date: 2026-12-07
- Implemented: No
- Commits: none

## Context

Dataset masks need to say what each part is and what whole it belongs to. Object names are made unique by Blender, so a repeated name becomes table.001 and cannot serve as a class.

## Decision

create_object takes an optional label, stored as the custom property label on the object and reported in the result. A part and its parent each carry their own label, so Cryptomatte Object and Asset layers can be mapped to part and whole classes. An empty label is rejected before Blender is called.

## Consequences

Labels survive renaming and duplicate names. The mapping from labels to mask ids is left to the dataset step.
