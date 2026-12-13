# 0069. An add-on of our own

- Status: Accepted
- Date: 2026-12-13
- Implemented: No
- Commits: none

## Context

Syren reaches Blender through the Blender Lab add-on (0011, 0016). That add-on refuses to listen until online access is on, although the connection stays on the computer. Setup therefore ends with a step that only the user can do, and the setting it asks for also lets other add-ons go online. The add-on has a fixed port and no key, so any program on the computer can run code in Blender. Its protocol is internal to another project.

## Decision

Syren gets its own small add-on, with the id `syren`, in `src/syren/add_on/`. It stays in this repository because both ends of the connection change together. None of it is copied from the Lab add-on.

It uses `multiprocessing.connection` from the standard library: a named pipe on Windows and a Unix socket elsewhere, so there is no port and no network, and online access does not matter. Each start of Blender makes a new random key and writes it with the address to `~/.syren/blender/`, which only the user can read. Both sides prove that they hold the key. Messages are JSON in bytes and never pickled objects, because unpickling can run code.

Threads receive and send, and code runs only on the main thread of Blender. A request whose client has gone is not run. With several Blenders open, the one started last is used.

The channel carries commands and small results. Pixels never pass through it: a render is a file, and the frames of a live run go through the ring in shared memory (0036, 0037), which the add-on can hold open between frames (0074).

It replaces the Lab add-on in one change, as if that had never been there. The zip, the host and port settings and the checks for online access go, and setup only knows our add-on. There is no step for people who have the Lab add-on, because syren is too new to have many users. This then replaces 0011 and 0016.

Before that change it has to be tested on macOS and Linux, and have the limits of 0073.

## Consequences

Setup has nothing left for the user to do after the change. A Lab add-on that is already installed stays in Blender until its owner removes it. We maintain the add-on and test it with each Blender release. Code in `add_on/` is several modules, unlike `blender_side/`, because Blender installs it instead of receiving it as source. Blender on another computer can no longer be used. The key keeps out other user accounts, but not a program that already runs as the user.

In Blender 5.3 on Windows, a connection during a render was answered in about 1 ms. The loop of a live run could therefore run inside Blender and still be stopped, which 0036 ruled out. That is decided with the live runs.
