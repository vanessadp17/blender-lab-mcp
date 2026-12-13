# 0054. Recognise and find projects

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [25b0c6e](https://github.com/vanessadp17/syren/commit/25b0c6e48a47a96a8363d8985882166884d7e13e), [84db3e8](https://github.com/vanessadp17/syren/commit/84db3e8ee644fd7f5471973d65457cf457094388), [0eb4002](https://github.com/vanessadp17/syren/commit/0eb40027e19c64380815fee1fa0a4d1e7bef1d58), [79e0aa2](https://github.com/vanessadp17/syren/commit/79e0aa2451af2af3e64ac6fd6ca69970cccffc2a), [90bb595](https://github.com/vanessadp17/syren/commit/90bb5951d19b500f7b375ae937b51a24100b1452), [20b5799](https://github.com/vanessadp17/syren/commit/20b5799012a79e1fd302c96cf4439494a61b1f6e)

## Context

A project made with blab is an ordinary blend file, so nothing in it says where it came from. The manifest beside it (0043) does, but it is lost when the file is moved or copied alone, and a file that is not in a folder of its own name never gets one. People also want to reach their blab projects from Blender's own file window as easily as their other files.

## Decision

A scene carries a mark: a custom property named `syren_info` (0061) that holds its origin, `created` or `edited`, and the syren version that last changed it. The origin is `created` when the file had never been saved when syren first marked it, or when a manifest is beside it, and `edited` otherwise. It is set once and then kept, also in a copy saved under another name.

Changing a file marks it, and saving does not. The user may ask syren to save a file that it never changed, or be asked to save one before another opens (0042), and that file is still only theirs. It is saved as Blender would save it, and gets no manifest either.

- Every tool that changes the scene sets the mark after the change and in the same request. It is therefore also there when the user saves from Blender's own menu, and a call that fails leaves none.
- `new_project`, saving under a new project name and setting a default profile set it too, because they make the file a syren project.
- `execute_blender_code` has a required argument `changes_scene`. The server cannot tell whether code changed anything, but the AI that wrote it can. A default would either miss changes or mark files that were only read.
- Tools that only read, and rendering, do not set it.

A project counts as ours when any of its scenes has the mark, because a new scene in the same file starts without one. Such a scene takes the origin that the file already has. Scenes linked from another file do not count. The project tools return the origin, or none for a normal Blender file.

The manifest stays. It can be read without Blender, and the mark cannot.

Projects stay in `Documents/Blender Lab` (0042), which people can see and back up, and not in the hidden folder of the config file. `syren setup` (0052) adds a bookmark named `Syren` (0061) to Blender's file window that points to `projects_dir`. It asks Blender for its config folder and writes to `bookmarks.txt` there, because Blender has no command that adds a bookmark without an open file window. The user's own bookmarks are kept, and running setup again updates ours instead of adding a second one. Setup asks first, or `--bookmark` says yes and `--no-bookmark` says no, and it asks for Blender to be closed, because an open Blender can write its own list over ours.

Blender does not save a bookmark's name when it is the same as the name of the folder. Ours is therefore the one that Blender shows as `Syren`, with or without a saved name. A folder that the user has already bookmarked under another name is not added again.

## Consequences

A project is recognised after it is moved, renamed or saved in Blender. Both parts were tried in Blender 5.3: the property survives those saves, and the bookmark is shown beside existing ones. Projects made before this have no mark until syren changes them again. The mark is visible in the scene's custom properties and anyone can remove or copy it, so it is a hint and not proof. The mark is wrong when an AI gives the wrong `changes_scene`. The format of `bookmarks.txt` is internal to Blender, so a test has to guard it, and each Blender version has its own file. After `projects_dir` changes, the bookmark is wrong until setup runs again. A user's own bookmark that Blender shows as `Syren` is taken for ours and replaced.
