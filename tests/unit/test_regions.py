import random
from array import array
from pathlib import Path

import pytest
from PIL import Image

from syren.dataset.regions import visible_boxes, visible_regions


def save_mask(folder: Path, size: tuple[int, int], pixels: list[int]) -> Path:
    path = folder / "objects.png"
    Image.frombytes("I;16", size, array("H", pixels).tobytes()).save(path)
    return path


def pixel_by_pixel(width: int, pixels: list[int]) -> dict[int, tuple[int, list[int]]]:
    found: dict[int, tuple[int, list[int]]] = {}
    for place, number in enumerate(pixels):
        y, x = divmod(place, width)
        area, (left, top, right, bottom) = found.get(number, (0, [x, y, x, y]))
        box = [min(left, x), min(top, y), max(right, x + 1), max(bottom, y + 1)]
        found[number] = area + 1, box
    found.pop(0, None)
    return found


def test_a_region_has_the_area_box_and_shape_of_an_object(tmp_path: Path) -> None:
    mask = save_mask(tmp_path, (4, 3), [0, 7, 0, 0, 0, 7, 7, 0, 263, 0, 0, 0])
    regions = visible_regions(mask)
    assert list(regions) == [7, 263]
    region = regions[7]
    assert (region.area, region.box) == (3, [1, 0, 3, 2])
    assert (region.cutout.mode, region.cutout.size) == ("L", (2, 2))
    assert list(region.cutout.tobytes()) == [255, 0, 255, 255]
    assert (regions[263].area, regions[263].box) == (1, [0, 2, 1, 3])


def test_every_one_of_more_than_255_objects_gets_its_own_box(tmp_path: Path) -> None:
    ids = [*range(1, 600), 32767]
    pixels = [0] * (300 * 200)
    for place, number in enumerate(ids):
        pixels[place // 30 * 10 * 300 + place % 30 * 10] = number
    boxes = visible_boxes(save_mask(tmp_path, (300, 200), pixels))
    corners = {n: (place % 30 * 10, place // 30 * 10) for place, n in enumerate(ids)}
    assert boxes == {n: [x, y, x + 1, y + 1] for n, (x, y) in corners.items()}


@pytest.mark.parametrize("count", [1, 3, 300])
@pytest.mark.parametrize("seed", range(20))
def test_regions_match_a_count_of_every_pixel(tmp_path: Path, seed: int, count: int) -> None:
    rng = random.Random(seed)  # noqa: S311 - repeatable test data, not a secret
    width, height = rng.randint(1, 150), rng.randint(1, 150)
    pixels = [0] * (width * height)
    for number in rng.sample(range(1, 32768), count):
        left, top = rng.randrange(width), rng.randrange(height)
        for y in range(top, min(top + rng.randint(1, 60), height)):
            for x in range(left, min(left + rng.randint(1, 60), width)):
                pixels[y * width + x] = number
    regions = visible_regions(save_mask(tmp_path, (width, height), pixels))
    assert {n: (r.area, r.box) for n, r in regions.items()} == pixel_by_pixel(width, pixels)


def test_a_mask_of_specks_gets_the_same_boxes(tmp_path: Path) -> None:
    rng = random.Random(1)  # noqa: S311 - repeatable test data, not a secret
    pixels = rng.choices([0, 1, 256, 257], k=40 * 30)
    boxes = visible_boxes(save_mask(tmp_path, (40, 30), pixels))
    assert boxes == {n: box for n, (_, box) in pixel_by_pixel(40, pixels).items()}


def test_a_mask_without_objects_has_no_boxes(tmp_path: Path) -> None:
    assert visible_boxes(save_mask(tmp_path, (2, 2), [0, 0, 0, 0])) == {}
