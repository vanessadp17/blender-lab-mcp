# 0075. A lock for each dataset

- Status: Accepted
- Date: 2026-12-13
- Implemented: Yes
- Commits: [3aa0269](https://github.com/vanessadp17/syren/commit/3aa02698ccf64c9849d50673dfa5d9fa598aa1b4)

## Context

Adding an image reads the state file of the dataset, takes a number, label ids and a split, and lets the layout write its files. Every AI client starts a syren process of its own (0071), so two of them can do this at once in one dataset. In a test, three processes that added 24 images lost one: two images got the same number. A shared json file that is read, extended and replaced can lose rows in the same way.

## Decision

A dataset is locked from reading its state file until the layout has written its files, the shared ones included. An export holds the lock for all its images. Rendering itself is outside the lock, so processes only wait for each other while files are written. After 60 seconds the wait ends with an error that names the dataset, and the render is kept in its staging folder.

The lock is a file beside the dataset, `.<dataset>.lock`, locked through the operating system with the library `filelock`. The system frees such a lock when its process ends, also after a crash. What counts is the lock and not the file, so a file that a crash leaves behind blocks nobody, and the next use removes it.

The file is deleted after each use. `filelock` does that on Windows only, because elsewhere one process could lock the deleted file while another locks a new one. It is safe to delete the file while the lock is still held, because `filelock` looks whether the file it locked was deleted, and then tries again. Twelve processes that took the lock 4800 times lost nothing, on Windows and on Linux.

Writing the locks ourselves takes `msvcrt` on Windows, `fcntl` elsewhere and care when the file is removed, and CI runs on Linux only. `filelock` is pure Python without dependencies of its own. A file that is created to say "in use" was rejected, because it stays in the way after a crash. The state file could be locked itself, without a file for the lock, but only with code of our own.

## Consequences

One more dependency. Images from several processes mix in one dataset in the order they arrive. A layout script that never returns blocks its dataset until its process ends. On a network drive the lock is only as good as the locks of that drive.
