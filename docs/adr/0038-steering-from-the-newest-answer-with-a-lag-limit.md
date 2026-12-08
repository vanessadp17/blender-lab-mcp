# 0038. Steering from the newest answer with a lag limit

- Status: Accepted
- Date: 2026-12-08
- Implemented: No
- Commits: none

## Context

In a live run the external program answers each frame with steering for the camera (0036). Its workers run in parallel and finish out of order. If frame N+1 had to wait for the answer to frame N, only one frame could be in flight and the extra workers would sit idle. The controller can act on a slightly stale answer, and we want to see afterwards which answer moved the camera for each frame, so that mistakes in our code or theirs can be traced.

## Decision

A worker of the external program writes its answer and the answer length into the slot it processed, then the answer sequence, which is the frame sequence it answers (0037). Before rendering frame N, the driver reads the answer sequences of all slots and keeps the newest answer it has seen, remembering it itself since slots are reused. An answer older than the one kept is ignored, so a late answer never undoes a newer one. Frames are rendered from the starting camera pose until the first answer arrives.

The payload format belongs to the external program. One adapter in the driver turns it into a camera pose, and it is the only code that depends on that format.

Each frame records the sequence of the answer it was steered by, in its slot header and in its dataset json, so every frame shows how stale its steering was and the decisions can be replayed offline.

A max_lag setting bounds staleness: the driver waits before rendering frame N while the newest answer is older than N minus max_lag. The slot count and max_lag are tuned together, because more frames in flight raise throughput only until the workers are busy and after that only add lag.

## Consequences

Steering lags by about the number of frames in flight, bounded by max_lag. The dataset of a live run can be checked frame by frame against the answers that drove it. A change to the external program's answer format touches only the adapter.
