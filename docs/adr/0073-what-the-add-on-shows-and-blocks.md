# 0073. What the add-on shows and blocks

- Status: Partly accepted
- Date: 2026-12-13
- Implemented: No
- Commits: none

## Context

Our add-on (0069) lets a program outside Blender change the open scene. The user cannot see from Blender that syren is connected or why Blender is busy. Several Blenders can be open, and an AI can close Blender or reset its preferences with one line of code.

## Decision

The sidebar of the 3D view gets a Syren panel. It shows whether syren is connected and what it is doing, and has a button to disconnect.

With several Blenders open, syren uses the one that was started last. The AI can list the open ones and switch to another.

Code from the AI cannot close Blender or reset its preferences: `wm.quit_blender`, `wm.read_factory_settings`, `wm.read_factory_userpref` and `wm.read_userpref` raise an error that says why. The list is kept in one place, because it is expected to grow. Saving over a file that syren did not make, removing files, and turning add-ons on or off are the first to consider.

A request that arrives during a render is told that Blender is rendering, instead of running into its time limit.

## Not confirmed yet

Proposed, and to be confirmed before they are built:

- Telling a request that Blender is rendering, instead of letting it run into its time limit.

## Consequences

The limits prevent accidents and are no protection: any other code still runs, and code can get around them. Each entry added to the list can also stop something a user asked for, so an entry needs a reason. The panel is the first part of syren that is drawn inside Blender, so it has to be checked with each Blender release.
