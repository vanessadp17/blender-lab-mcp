# 0036. Live runs with a shared-memory data plane

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

A dataset can already be built through MCP alone: render_camera writes numbered images with their metadata (0026). We also want live runs, where Blender renders frame after frame and two consumers take each frame: our app, which stores the frames as a dataset so we can check our own code, and an external program, which analyses each frame and answers with steering for the camera.

The closer to photorealism the better, so frames are Cycles renders with many pixels. Even on a GPU with a denoiser, a 4K frame takes roughly 0.3 to 2 seconds. Next to that, a loopback socket round trip costs microseconds, but encoding and decoding a 33 MB frame as PNG costs about 100 to 300 ms, 10 to 30 percent of the frame. The model behind MCP works at seconds per call and cannot watch a stream. Blender runs bpy only on its main thread and a render blocks it, so a loop running inside Blender would leave the socket unable to stop it.

## Decision

MCP is the control plane and shared memory is the data plane. MCP tools start and stop a live run and return the latest frame on request; the model never sits inside the loop, and the external program steers directly.

Our server drives the loop as a background task that sends one execute request per frame through the Lab add-on socket (0011). The run can stop between any two frames and we still ship no add-on of our own. The blender-side code renders the frame and copies its pixels into a slot of a ring in shared memory (0037), made with `multiprocessing.shared_memory` from the standard library. Windows frees a segment when its last handle closes, so Blender keeps its handle in `bpy.app.driver_namespace` between requests. Pixels never cross the socket and never pass through an image codec inside the loop.

Our app reads frames from the ring and writes them in the 0026 layout, a numbered image with its json, from the slot header. A live run and an MCP-only dataset therefore produce the same files.

Live runs and datasets render with the same engine, Cycles, so a model trained on a dataset sees the same renderer live. Live runs get their speed from persistent data, which keeps the scene and BVH between frames when only the camera moves, from few samples with a GPU denoiser, and from rendering at the resolution the consumer needs, not from a cheaper engine.

## Consequences

Blender must run on the same machine as the server and the consumers, as renders already require. Blender does not expose the pixels of its render result directly, so reading them back goes through a compositor viewer node or an uncompressed file. Which one works in Blender 5.3, and the frame rates it reaches, are settled by a spike before the tools are built. The frame rate is bounded by the render, expected around 1 to 3 frames a second at 4K on a GPU and more at lower resolutions, plus a few milliseconds of socket overhead per frame.
