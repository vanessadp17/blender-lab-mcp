# 0098. The thing before the action in commands

- Status: Accepted
- Date: 2026-12-14
- Implemented: No
- Commits: none

## Context

People need commands to make, change and remove their own camera profiles, and later dataset layouts and projects, and to find the folders these are kept in. The commands Syren has name the thing first, as in `syren dataset export` and `syren config set`. GitHub's command line does the same with `gh repo create`. Microsoft's guide for command lines says that an option gives a command its parameters and does not name an action.

Camera profiles are the only profiles today. Others may follow, such as one for a lens that is used on several cameras.

## Decision

A command is the thing, then the action, then the name: `syren camera-profile create my_phone`.

| Thing | Actions |
|---|---|
| `camera-profile` | `create`, `edit`, `delete`, `dir`, and `list` in place of the `profiles` command that was planned |
| `dataset-layout`, `project` | `dir` now, and `create`, `edit` and `delete` later |
| `assets` | `dir` |

`delete` removes only profiles of the user and refuses a built-in one. It asks first, and follows the rule for consent in 0053: `--yes` answers the question, and is required without a terminal. It does not need to read the profile, so a broken one can be removed.

`dir` prints the path of the folder and opens it in the file manager. A program cannot move the terminal that started it to another folder, so when its output goes to another command it only prints, and `cd (syren camera-profile dir)` works. A folder that does not exist yet is made.

Rejected:
- The action first, as in `syren create camera-profile`, because it differs from the commands Syren has.
- Flags for actions, such as `--del`.
- `profile` as the name, because it becomes unclear once there is a second kind.
- `camera` as the name, because it also means a camera in the scene.

## Consequences

`camera-profile` and `dataset-layout` are long to type. They are the names for now, and can change freely until the first release that has them. `syren dataset layouts` and `syren dataset test` stay where they are, so layouts are found in two places until `dataset-layout` gets its other actions.

A scene keeps the values of its cameras, so it still works when their profile is deleted. A project that has the profile as its default must be given another one. Deleting a profile that replaced a built-in one brings the built-in one back.
