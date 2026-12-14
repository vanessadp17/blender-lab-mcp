# 0091. Modes in device profiles

- Status: Accepted
- Date: 2026-12-14
- Implemented: Yes
- Commits: [d110512](https://github.com/vanessadp17/syren/commit/d11051203f3bfc5959a094bcb7648ab72597b01b), [ea5d8bb](https://github.com/vanessadp17/syren/commit/ea5d8bb9902d0364c76022eef50d4a443796daa1), [9748bae](https://github.com/vanessadp17/syren/commit/9748bae97329245f00cb4ff1e32646375a3c37fe)

## Context

A profile describes only the default photo mode of each lens (0027). Phones also take photos with more pixels, such as 48 MP, and use only part of the sensor in other modes. Built-in profiles are part of the package, so a user cannot add a missing mode to one.

## Decision

A lens may have `modes`, each with a name, a `resolution_px`, a `sensor_width_mm` or both, and a source. What a mode leaves out comes from the lens. `optics` takes `mode` beside `profile` and `lens` (0089), and without it the default photo mode is used. A mode together with a sensor width is an error. With a resolution it is a preview.

A mode stores the exact size, because 48 MP is a name for several sizes. A name that ends in `mp` must match the number of pixels within five percent, which catches typos. Mode names may start with a digit.

Each tool that saves writes one part of the file, with the same fields and the same checks as the file: `save_profile` a lens and `save_mode` a mode. `profile_from_photo` can save a mode too. `copy_profile` copies a profile to a new name among the custom ones, with its sources, so a built-in phone can be extended. Saving a lens keeps the rest of the profile.

`profile_from_photo` refuses a photo with digital zoom as a normal lens: one whose `DigitalZoomRatio` is above 1.01, because iPhones write up to 1.002 without zoom, or whose focal length matches a saved lens while its 35mm equivalent does not. A photo that is not 4:3 or 3:2 is probably cropped, but some sensors have other shapes, so it gets a warning. For a mode, the photo is compared with the saved lens, so a zoom that is already in the 35mm equivalent is not counted twice. Only what differs from the lens is saved. Focal lengths within 2% count as the same lens, because an iOS update changed the one an iPhone writes by 1.4%. Equivalents less than 1 mm apart count as the same, because EXIF rounds them to whole millimetres. A photo that differs in nothing is refused, because it is the default mode.

`list_profiles` shows each lens with its modes. It lists the good profiles beside a broken one and says what is wrong with that one.

A fixed list of megapixel values was rejected because phones keep adding new ones. A mode for 16:9 was rejected because a crop does that (0088). A mode argument on `save_profile` was rejected because a mode has no focal length or f-number of its own. Changing built-in profiles in place was rejected because an upgrade would overwrite them.

## Consequences

This lifts the limit of 0027 that only the default mode is described. Its rule for sources stays: a built-in phone has no mode until its values are found. Old profiles still load, but an older version of Syren refuses a profile with modes. Lenses in the result of `list_profiles` become objects instead of names. A copied profile does not get later corrections of the built-in one.
