# 0074. The frame ring as a module

- Status: Partly accepted
- Date: 2026-12-13
- Implemented: No
- Commits: none

## Context

The frames of a live run go through a ring in shared memory (0036, 0037). The add-on (0069) writes them. The server and a client on the same machine (0070) both read them, and so does an external program in another language.

## Decision

The ring is a module of its own, `syren.ring`, with the layout, one writer and the readers. Placed in the server or the client, it would make the others depend on that one. It uses only the standard library, because a copy goes into the add-on when that is packed. People who use `syren.client` never see it.

It carries frames only. Commands stay on the private channel (0069), where they are small and need an answer.

0037 changes before any code, because the external program depends on the layout:

- Any number of reader groups, set when a run starts, instead of two.
- Two kinds of reader: those that get every frame and hold the run back, and those that only take the latest and never do.
- A reader of the latest frame can tell that it was overwritten while it was read.
- Several images in a slot, for masks, depth and normals, and a block for objects and labels.

## Not confirmed yet

Proposed, and to be confirmed before they are built:

- The ring as a module of its own, and not a part of the server or the client.

## Consequences

Writing a 33 MB frame to shared memory took 2.6 ms, and eight programs that each copied it at the same time took 32 ms, so the ring is not what limits a run. The add-on and the package each hold a copy of the module, and the layout version (0037) shows when they differ.
