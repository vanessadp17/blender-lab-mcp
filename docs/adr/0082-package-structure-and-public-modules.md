# 0082. Package structure and public modules

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [40f7b91](https://github.com/vanessadp17/syren/commit/40f7b912460d59acb66ce6190e734d302487dc25), [459c011](https://github.com/vanessadp17/syren/commit/459c011677d05a018563d9cd30887f5ecbd832eb), [d93c5ac](https://github.com/vanessadp17/syren/commit/d93c5ac9570ae82bc5de6dde952f13a4092e2972)

## Context

Most modules of syren lie side by side in `src/syren/`. Five of them are only about datasets, and nothing shows that they belong together. The files we ship are in `assets/` (0051) and `dataset_layouts/` (0057), which have the same names as the folders of the user beside `config.json`, so it is easy to take one for the other.

A server and a client for programs are planned (0070). Python lets a program import every module of an installed package, so without a stated list nobody can tell which names will stay.

## Decision

**Datasets.** The five modules move into a package, `syren.dataset`, and keep their names:

```
src/syren/dataset/
  __init__.py          the public names only
  dataset.py
  layouts.py
  layout_writer.py
  layout_library.py
  regions.py
```

The names keep `layout_`, because the package is about datasets: `writer.py` would seem to write all of a dataset. `dataset.py` does several jobs, so after the move the state file, the index and the sample images get modules of their own. Moving and splitting are separate changes, so that the move has no new logic.

**Built-in files.** What we ship as data is in one folder, with the same names inside as on the side of the user:

| Shipped, read only | The user's own, beside `config.json` |
|---|---|
| `src/syren/builtin/camera_profiles/` | `assets/camera_profiles/` |
| `src/syren/builtin/dataset_layouts/` | `dataset_layouts/` |

They stay in the package and are not copied to the user, for the reasons in 0051. Folders and settings of users do not change.

**Everything else stays where it is.** A folder for a single small module only makes its imports longer. `blender_side/` has to stay a set of modules that each work alone, because they are sent to Blender as source. `cli.py`, `setup.py` and `steps.py` could form a group, but our own add-on (0069) changes `setup.py` first. New parts such as `add_on/`, the client and the server get a place when they are built.

**Public modules.** A name is public when it is in the `__all__` of one of these modules. Everything else can change in any release.

| Module | Public |
|---|---|
| `syren.dataset` | `default_layout` and `Render`, which layout scripts already use (0046) |
| `syren.client`, `syren.server` | once they are built (0070) |

The frame ring (0074) is internal at first. A Python program gets its frames from `syren.client`, and a program in another language depends on the layout in memory (0037) and not on our module. Making it public later breaks nobody, while taking it back would.

A test checks the public names of each of these modules, and that `syren.dataset` and `syren.client` load without MCP.

## Consequences

The public list is a promise: removing or renaming a name on it is a breaking change, so it starts short. Nothing stops a program from importing an internal module, but it does so at its own risk.

Code that imports `syren.layouts`, `syren.layout_writer`, `syren.layout_library` or `syren.regions` has to change. These were never documented. Tests that replace a value in `syren.dataset` have to replace it in `syren.dataset.dataset`.

Branches that edit the moved files have to be rebased, so the move comes before the new dataset formats (0059). The history of a moved file needs `git log --follow`.
