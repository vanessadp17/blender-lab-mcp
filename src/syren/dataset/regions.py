import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops

# reading every row is faster from about one change of id in 16 pixels, such as grass
BUSY = 16
MARK = re.compile(b"\x01")


@dataclass(frozen=True)
class Region:
    area: int
    box: list[int]
    cutout: Image.Image


def visible_regions(object_mask: Path) -> dict[int, Region]:
    size, data = _read(object_mask)
    low, high = Image.frombytes("LA", size, data).split()
    regions: dict[int, Region] = {}
    for number, box in _boxes(size, data).items():
        corners = (box[0], box[1], box[2], box[3])
        cutout = ImageChops.darker(
            _only(low.crop(corners), number & 255), _only(high.crop(corners), number >> 8)
        )
        regions[number] = Region(cutout.histogram()[255], box, cutout)
    return regions


def visible_boxes(object_mask: Path) -> dict[int, list[int]]:
    return _boxes(*_read(object_mask))


def _read(object_mask: Path) -> tuple[tuple[int, int], bytes]:
    with Image.open(object_mask) as image:
        return image.size, image.tobytes()


def _only(band: Any, value: int) -> Image.Image:
    return band.point([255 if level == value else 0 for level in range(256)])


def _boxes(size: tuple[int, int], data: bytes) -> dict[int, list[int]]:
    width, height = size
    # two bytes for each pixel, compared with the pixel to the left
    pairs = Image.frombytes("L", (2 * width, height), data)
    changes: Any = ImageChops.difference(pairs, pairs.crop((-2, 0, 2 * width - 2, height)))
    marks = changes.point([0] + [1] * 255).tobytes()
    busy = marks.count(1) * BUSY > width * height
    boxes = _from_rows(size, data) if busy else _from_runs(size, data, marks)
    boxes.pop(0, None)
    return boxes


def _from_runs(size: tuple[int, int], data: bytes, marks: bytes) -> dict[int, list[int]]:
    width, height = size
    pixels = memoryview(data).cast("H")
    starts = [found.start() // 2 for found in MARK.finditer(marks)]
    boxes: dict[int, list[int]] = {}
    for start, end in pairwise([*starts, width * height]):
        top, left = divmod(start, width)
        # a run at the right edge goes on over the background of the next row
        right = min(left + end - start, width)
        box = boxes.setdefault(pixels[start], [left, top, right, top])
        box[0] = min(box[0], left)
        box[2] = max(box[2], right)
        box[3] = top + 1
    return boxes


def _from_rows(size: tuple[int, int], data: bytes) -> dict[int, list[int]]:
    image = Image.frombytes("I;16", size, data)
    rows = _spans(image)
    columns = _spans(image.transpose(Image.Transpose.TRANSPOSE))
    return {
        number: [columns[number][0], top, columns[number][1], bottom]
        for number, (top, bottom) in rows.items()
    }


def _spans(image: Image.Image) -> dict[int, tuple[int, int]]:
    pixels = memoryview(image.tobytes()).cast("H")
    spans: dict[int, tuple[int, int]] = {}
    for row in range(image.height):
        for number in set(pixels[row * image.width : (row + 1) * image.width]):
            spans[number] = spans.get(number, (row, row))[0], row + 1
    return spans
