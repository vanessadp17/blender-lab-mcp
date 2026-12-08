# 0037. Frame ring with single-writer fields

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

A live run (0036) has one producer, Blender, and two consumer groups, our app and the external program. Each group runs several workers that take turns: ours copy and compress frames, theirs analyse frames and answer. Both groups must finish every frame. The producer and our app are Python, which has no atomic read-modify-write and no memory fences on shared memory, while the external program is native code. Resolution differs between runs and cameras, and so does the size of an answer.

## Decision

The ring is one shared-memory segment holding a control block and k slots. The control block holds a magic number and layout version, the segment name, a generation counter, the slot pixel capacity, the answer capacity and the driver's write sequence. Each slot holds a header, then the answer, then the pixels. The header holds the frame sequence, width, height, pixel format, camera pose and intrinsics, the answer the camera was steered by (0038), one done sequence per consumer group, and the answer length and sequence.

Every field has exactly one writer, so no side ever needs an atomic read-modify-write on memory another side writes. Blender writes the pixels, then the header, then the frame sequence last. Each consumer group has one dispatcher, the only reader that watches frame sequences, and it hands slot indices to its workers, which attach to the segment and read the slot without copying. Workers never race each other for a frame, and the worker that finishes a slot writes its group's done sequence. Workers finish out of order, which is why completion is tracked per slot and not by one cursor per group.

The ring applies backpressure and never drops a frame: the driver renders frame N only once every group's done sequence in slot N mod k equals that slot's previous frame sequence, so the slowest group sets the pace. Our workers mark a frame done once they have copied it out, before compressing it, so storing the dataset does not slow the run. Readers poll the headers; at a few frames per second, checking every millisecond costs nothing and avoids cross-language signalling. k should be the worker count of the slowest group plus two, one slot being rendered and one spare.

Starting a run takes the resolution, pixel format, slot count and answer capacity, and sizes the segment from them. The slot size is a capacity, and each frame records its real width, height and format, so any resolution up to the capacity works mid-run. An answer records its length and stays within the answer capacity. Growing past the capacity is deferred: it would bump the generation and name a new segment that consumers reattach to once every slot of the old one is done. Until then, a larger resolution means a new run.

The Python side writes header fields through `ctypes.c_int64.from_buffer` views, relying on x86-64, where aligned 8-byte stores are single instructions and stores are not reordered with other stores. The native side uses acquire loads and release stores.

## Consequences

The Python side of the ring is correct on x86-64 only; ARM needs a lock or a small C extension. Memory is k times the slot capacity, about 265 MB for 8 slots of 4K RGBA at 8 bits. The layout is a contract with the external program, so the magic number and version are checked on attach and the layout is tested from both sides.
