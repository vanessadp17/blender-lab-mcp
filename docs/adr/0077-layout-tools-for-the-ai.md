# 0077. Layout tools for the AI

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [157c932](https://github.com/vanessadp17/syren/commit/157c9329d5c3ec77dd33d72610592f45c4653ba7)

## Context

A layout file (0057) is data, so an AI may read, write and save one. To do that it has to know which layouts there are, which fields exist and what a draft would make, and it must not damage what the user already has.

## Decision

There are three tools, and none of them needs Blender:

- `list_layouts` gives every layout with its description, its splits and what Blender renders for it, and every field with a short text. The texts are in the same table as the fields, so a new field cannot be added without one. A layout of the user that cannot be read is listed with its problem and does not hide the others.
- `preview_layout` takes a name or a draft. It returns the complete layout after `extends`, the files made from three made-up images, the contents of the data files, and what Blender would render.
- `save_layout` tries the layout in the same way and stores it as it was given, with its `extends`.

Saving needs no question to the user, because a new layout changes nothing by itself. Replacing one needs `replace=True`, and the tool text says to pass that only when the user asks for it. The server cannot know what the user said, so this relies on the AI. What can be lost is one small file: datasets keep their own copy (0057).

The format is explained in the text of `preview_layout`, where a draft is written, and not in the instructions of the server, which every conversation pays for.

## Consequences

A layout that extends another follows it when that one changes, until a dataset is started. The preview shows how files look, not how they look for the user's scene.
