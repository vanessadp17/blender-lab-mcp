# Measuring a video mode

A phone often films with only part of its sensor, so a video shows less of the scene than a photo from the same place. Makers rarely say how much less. This page is how to measure it and save it as a mode of a lens, such as `video_4k30`. Renders through that mode are still images with the view of the video.

You need the phone, a tripod or another way to keep it still, and a flat object with straight sides, such as a poster on a wall.

## What changes the view

Measure one mode for each combination you need. Each of these can change how much of the sensor is used:

- the lens
- the resolution and the frame rate
- the stabilisation
- the zoom

## Set up the phone

The names of the settings are those of an iPhone. They can differ between versions of iOS.

1. Settings > Camera > Record Video: choose the resolution and frame rate.
2. On the same page, write down whether Enhanced Stabilization is on. Apple turns it on by default and says that it crops in slightly. Leave it on for the first mode.
3. On the same page, turn on Lock Camera, so the phone does not change lens while it films.
4. In the Camera app, leave Action mode off. It is another kind of stabilisation and a mode of its own.
5. Use the lens at its own zoom. For the main lens of an iPhone 16 Pro that is 1x at 24 mm, not the 28 mm or 35 mm that the same button can give.

## Take the photo and the video

1. Put the phone on the tripod, level and facing the object straight on, at least 1 m away. Closer than that, a phone can change to its macro lens.
2. Put the object in the centre. It should fill half to three quarters of the width in video, with both sides visible.
3. Take a photo in the normal photo mode, without zoom.
4. Change to video without moving the phone, check that the zoom is the same, and film five seconds.
5. Do this three times in all, each from another distance. Three results that agree show that nothing moved.

Copy the original files to a computer. A screenshot, or a file sent through a chat app, can have another size.

## Check the files

Photo: its EXIF must have the focal length and the 35mm equivalent of the lens in its profile, and its size must be the `resolution_px` of the lens. For the main lens of an iPhone 16 Pro these are 6.765 mm, 24 mm and 5712 x 4284. If they differ, the phone used another lens, a zoom or another photo mode.

Video: take a frame from the middle with [ffmpeg](https://ffmpeg.org). The image must have the size you chose, such as 3840 x 2160:

    ffmpeg -ss 2 -i IMG_0002.MOV -frames:v 1 frame.png

## Work out the width

Open both images in a program that shows the pixel under the pointer. At the same height in both, find the left and the right side of the object. Its width is the difference. If the phone was upright, do the same along the long side of both images.

    photo share  = width of the object in the photo / width of the photo
    video share  = width of the object in the frame / width of the frame
    part used    = photo share / video share
    sensor width = sensor width of the lens x part used

This prints the sensor width of the lens:

    uv run python -c "from pathlib import Path; from syren.profiles import load_lens; print(load_lens(Path('.'), 'iphone_16_pro', 'main').sensor_sizes())"

An example with made-up pixels, for the main lens of an iPhone 16 Pro, which is 9.757 mm wide:

| | Object | Image | Share |
|---|---|---|---|
| Photo | 2285 px | 5712 px | 0.400 |
| Video | 1920 px | 3840 px | 0.500 |

The part used is 0.400 / 0.500 = 0.8, and the sensor width is 9.757 x 0.8 = 7.806 mm.

Use the mean of the three results. If they are more than 1 percent apart, something moved or the phone changed lens, so take them again.

- A part of 0.99 to 1.01 is the full width. Save the mode without a sensor width.
- A part above 1.01 means that the photo shows less than the video. Check the zoom and the lens of both before you trust it.

## Name and save it

| Name | Meaning |
|---|---|
| `video_4k30` | 4K at 30 fps with the stabilisation the phone has by default |
| `video_4k30_nostab` | the same with stabilisation off |
| `video_4k30_2x` | the same filmed at 2x |

`optics` takes a `zoom` or a `mode` and not both, because zoom picks the mode itself. Video with a zoom is therefore a mode of its own. Measure it in the same way, with the photo at the normal zoom of the lens and the video at 2x.

To keep the mode for yourself, ask the AI to copy the built-in phone and save the mode in the copy:

    copy_profile(profile="iphone_16_pro", new_profile="my_iphone")
    save_mode(profile="my_iphone", lens="main", mode="video_4k30", resolution_px=[3840, 2160],
              sensor_width_mm=7.806, source="measured on my iPhone 16 Pro, 2026-12-20")

A camera with `{"profile": "my_iphone", "mode": "video_4k30"}` then has the view of the video. To compare, rebuild the object at its real size and distance: it should fill the same share of the render as of the frame.

To add the mode to a built-in phone, add a row to the table below, and the mode to its lens in `src/syren/assets/camera_profiles/`. The source of a built-in mode starts with a link, so it links to this page:

```json
"video_4k30": {
  "resolution_px": [3840, 2160],
  "sensor_width_mm": 7.806,
  "source": "https://github.com/vanessadp17/syren/blob/dev/docs/video_modes.md, measured on an iPhone 16 Pro, 4K 30 fps, default stabilisation, 2026-12-20"
}
```

## Measurements

Only real measurements go here. Part used is the mean of the three.

| Phone | Lens | Mode | Stabilisation | iOS or Android | Part 1 | Part 2 | Part 3 | Part used | Date |
|---|---|---|---|---|---|---|---|---|---|
| none yet | | | | | | | | | |

## What it does not tell

- The sensor width of a lens comes from a 35mm equivalent that is rounded to whole millimetres. That can be 2 percent off at 24 mm and 4 percent at 14 mm or less, and the video mode has the same error. The part used does not.
- Syren takes the detail of a mode from the sharpest photo mode of the lens. If the phone films with fewer pixels than that, the render is sharper than the video.
- There is no motion, rolling shutter or movement of the stabilisation.
- A new version of the phone's software can change the crop, which is why the table has the version.
