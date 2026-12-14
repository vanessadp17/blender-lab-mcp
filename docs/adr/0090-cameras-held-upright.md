# 0090. Cameras held upright

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [841b5c1](https://github.com/vanessadp17/syren/commit/841b5c1e1b34f9faa37d31713c958785efca7c17)

## Context

Profiles describe the landscape frame of each lens (0027), but phone photos are often taken upright. A tall crop (0088) of a landscape frame is only a narrow strip of it: 9:16 of 4032 x 3024 is 1701 x 3024, while the phone held upright gives 3024 x 4032 and sees more above and below.

## Decision

`portrait` turns the frame upright. It swaps the two sides of the sensor and of the resolution, after the lens, mode and zoom are known and before the crop and the aim. `false` turns it back, and leaving it out keeps what the camera has. It is kept on the camera with the full frame, and the json of a render records it.

The camera does not roll. Its sensor has another shape, so the level aim of 0025 and the frame offset work as before. A crop by size counts in the upright frame. `resolution_px` stays the size of the wide image. A frame that is already taller than wide stays as it is, because swapping its sides would lay it flat.

A roll of 90 degrees was rejected because the image would be saved on its side. Upright copies of the profiles were rejected because they would repeat every lens.

## Consequences

Every profile works both ways without new data. A crop by size can stop fitting when the camera is turned, which is the same error as after a change of lens.
