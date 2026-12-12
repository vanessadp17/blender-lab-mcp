# 0062. GPL-3.0-or-later

- Status: Accepted
- Date: 2026-12-12
- Implemented: Yes
- Commits: [fa26b59](https://github.com/vanessadp17/syren/commit/fa26b592c07c58d725dab82dac55c2eb2c3ccc75)

## Context

The repository had no licence, so nobody else could legally use or share it, and it is about to be published on PyPI. Our code in `blender_side/` uses `bpy`, and Blender asks that published code using it has a licence compatible with the GPL. The package will also include the Blender Lab add-on, which is under GPL-3.0-or-later (0016, 0052).

## Decision

Syren is licensed under the GNU General Public License v3.0 or later. Both authors agreed. `LICENSE` holds the unmodified text, and the package metadata names it as `GPL-3.0-or-later`.

A permissive licence for the server and the GPL only for `blender_side/` was considered. It would mean two licences in one small package, for no benefit we need.

## Consequences

Anyone may use, change and share syren, also commercially, but a changed version they distribute has to come with its source under the same licence. Images and datasets made with it are not covered. Code copied into the project needs a licence compatible with the GPL, and the agreement of every contributor is needed to change the licence later.
