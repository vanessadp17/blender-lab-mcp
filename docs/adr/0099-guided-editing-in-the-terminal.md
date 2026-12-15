# 0099. Guided editing in the terminal

- Status: Partly accepted
- Date: 2026-12-14
- Implemented: No
- Commits: none

## Context

A camera profile of your own is made through an AI client or by writing JSON by hand. Nobody leads a person through the fields, and a mistake only shows when the file is loaded. With modes and zoom (0091, 0092, 0094) a profile has several levels, which makes it harder to write by hand.

0053 keeps tools with many exact values for the AI, gives every question of a command a flag, and found a full-screen library more than a few questions need. A profile is many values, but people read them from a data sheet or a photo and want to type them in themselves.

## Decision

`syren camera-profile create` and `syren camera-profile edit` open an editor in the terminal. `create` starts from an empty profile, from an existing one or from pasted JSON. The editor:

- shows the whole structure, and lets the user go into a part and back out of it
- checks the profile on every key press, marks each wrong line and says why
- explains the selected field
- replaces the selected part with pasted JSON, and changes nothing when the paste is not JSON
- undoes changes
- saves only a valid profile, and asks before it drops changes

`edit` also opens a profile with mistakes. It refuses a built-in one and names the `create` command that copies it.

The fields and the checks come from the same model that loads the file (0097), so the editor and the loader cannot disagree, and a new field appears without work on the editor. The editor does not know about cameras, so that dataset layouts can use it later.

This changes 0053 for this one case: the fields of a profile have no flags, and without a terminal the command stops and changes nothing. The screen is drawn with prompt_toolkit, which questionary already brings, so there is no new dependency.

The editor is built once the profile format has modes and zoom.

## Not confirmed yet

How the editor looks is open: the arrangement of the screen, the colours and signs, the keys and the wording. Before any of it is built, at least three different mockups that run in a terminal are tried on the same tasks and changed in rounds until one is chosen. This ADR then records the choice.

## Consequences

A profile can be made without an AI client and without knowing the format. The editor has to be tested with key presses, and by hand in the common terminals.

Some checks of the model only run once the fields they compare are valid, such as the one for a single sensor size, so the explanation of those fields has to say it earlier. The model accepts any name for a lens, so names are checked when they are typed. The body of a dataset layout has no fixed fields, so layouts need another way to edit it.
