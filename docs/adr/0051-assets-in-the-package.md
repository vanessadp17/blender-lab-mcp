# 0051. Assets in the package

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [465007e](https://github.com/vanessadp17/blender-lab-mcp/commit/465007e81a03178a4ef1620667abe0c1f54022f4), [97a4eb8](https://github.com/vanessadp17/blender-lab-mcp/commit/97a4eb8da46e1b03fc56bc3e93a9b067a6c1166e), [1bbbec2](https://github.com/vanessadp17/blender-lab-mcp/commit/1bbbec2c6eedb7bddeef1fe3a4c2526ef3814bb6)

## Context

Device profiles were read from `assets/profiles/` in the repository (0027), found from where the package is. An installed blab has no repository around it, so it found none of the built-in profiles. It saved custom ones to a folder inside the Python environment, where an upgrade can delete them. Output had the same problem and moved beside the config file (0045).

## Decision

The `assets/` folder moves into the package as `src/blender_lab/assets/`, and `profiles/` in it becomes `camera_profiles/`. What we ship is always read from there and never written to.

The user has an `assets/` folder with the same layout beside `config.json`, for example `%LOCALAPPDATA%\blender-lab\assets` on Windows. Custom profiles are saved in its `camera_profiles/custom/`. `assets_dir` and `profiles_dir` now name the user's folders only, and `profiles_dir` still follows `assets_dir` unless it is set.

Built-in profiles are not copied to the user's folder. A copy would have to be refreshed after every upgrade, and an edit to one would be lost.

A new custom profile cannot take the name of a built-in one, as before. When a later version adds a built-in profile under a name the user already has, the user's profile keeps being used and can still be changed, so an upgrade never alters a render without notice.

Nothing needs the source checkout any more, so the `root` setting is removed.

Changed by 0082: what we ship moves to `src/syren/builtin/`. The user's folder stays as it is.

## Consequences

An installed copy has the same profiles as a checkout, and the profiles change only with a new version. Custom profiles survive upgrades and reinstalls. Anyone with files in `assets/profiles/custom` of a checkout has to move them, and a stored `root` setting has to be removed. Large files in `assets/` would now also make the package larger. A user whose profile hides a newer built-in one only sees that in the list of profiles, where it is marked as custom.
