# 0054. Recognise and find projects

- Status: Accepted
- Date: 2026-12-12
- Implemented: Partial
- Commits: [25b0c6e](https://github.com/vanessadp17/syren/commit/25b0c6e48a47a96a8363d8985882166884d7e13e)

## Context

A project made with blab is an ordinary blend file, so nothing in it says where it came from. The manifest beside it (0043) does, but it is lost when the file is moved or copied alone, and a file that is not in a folder of its own name never gets one. People also want to reach their blab projects from Blender's own file window as easily as their other files.

## Decision

A scene carries a mark: a custom property named `blender_lab` that holds its origin, `created` or `edited`, and the blab version that last changed it. The origin is `created` when the file had never been saved when blab first changed it, or when a manifest is beside it, and `edited` otherwise. It is set once and then kept.

`new_project`, `save_project` and every tool that changes the scene set the mark, in the same request as the change, so it is also there when the user saves from Blender's own menu. Tools that only read do not set it. `execute_blender_code` does not either, because the server cannot tell whether the code changed anything. A project counts as ours when any of its scenes has the mark, because a new scene in the same file starts without one. `open_project` returns the origin, or none for a normal Blender file.

The manifest stays. It can be read without Blender, and the mark cannot.

Projects stay in `Documents/Blender Lab` (0042), which people can see and back up, and not in the hidden folder of the config file. `syren setup` (0052) adds a bookmark named `Syren` (0061) to Blender's file window that points to `projects_dir`. It asks Blender for its config folder and writes to `bookmarks.txt` there, because Blender has no command that adds a bookmark without an open file window. The user's own bookmarks are kept, and running setup again updates ours instead of adding a second one. Setup asks first, or `--bookmark` says yes and `--no-bookmark` says no, and it asks for Blender to be closed, because an open Blender can write its own list over ours.

Blender does not save a bookmark's name when it is the same as the name of the folder. Ours is therefore the one that Blender shows as `Syren`, with or without a saved name. A folder that the user has already bookmarked under another name is not added again.

## Consequences

A project is recognised after it is moved, renamed or saved in Blender. Both parts were tried in Blender 5.3: the property survives those saves, and the bookmark is shown beside existing ones. Projects made before this have no mark until blab changes them again. The mark is visible in the scene's custom properties and anyone can remove or copy it, so it is a hint and not proof. A file that only `execute_blender_code` changed stays unmarked until `save_project`. The format of `bookmarks.txt` is internal to Blender, so a test has to guard it, and each Blender version has its own file. After `projects_dir` changes, the bookmark is wrong until setup runs again. A user's own bookmark that Blender shows as `Syren` is taken for ours and replaced.
