"""Turns the building pictures in design/buildings into small cut-out pictures for the client:

    python scripts/cut_buildings.py

Removes the grey background, the shadow and the slab of soil below. Needs Pillow, NumPy and SciPy, which the
game itself does not use.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = Path(__file__).parents[1]
FROM, TO = ROOT / "design/buildings", ROOT / "client-godot/art/buildings"
FLAT = 0.56  # as in the client
WIDE = 256  # pixels from the left to the right corner of the plot
# building: (picture, pixels of soil to cut off, shape of the plot, or its right corner if one side is longer)
PICTURES = {
    "housing_district": ("image_3dbe1501.jpg", 32, "square"),
    "farm": ("image_46ee5290.jpg", 32, "square"),
    "education_center": ("image_767c94a3.jpg", 32, "square"),
    "quarry": ("image_a7802556.jpg", 48, "square"),
    "water_plant": ("image_ad9c82b.jpg", 32, "square"),
    "machine_factory": ("image_d93c5064.jpg", 32, "square"),
    "renewable_power": ("image_dafc069b.jpg", 32, "square"),
    "timber_mill": ("image_efc1bab1.jpg", 32, "square"),
    "iron_mine": ("image_f4e7fc20.jpg", 48, "square"),
    "clinic": ("hospital.jpg", 32, 973),
    "warehouse": ("warehouse.jpg", 14, "square"),
    "park": ("park.jpg", 40, "cut corners"),
    "construction": ("image_3cc7b6a6.jpg", 40, "cut corners"),
    "transport_terminal": ("image_f58d9cce.jpg", 44, "cut corners"),
    "car_park": ("image_e3edcb19.jpg", 44, "cut corners"),
    "square": ("image_ebcc433b.jpg", 44, "cut corners"),
}


def cut(name: str, soil: int, shape: str | int) -> Image.Image:
    rgb = np.asarray(Image.open(FROM / name).convert("RGB")).astype(float)
    light = rgb.mean(axis=2)
    smooth = ndimage.gaussian_filter(light, 1.2)
    slope = np.hypot(ndimage.sobel(smooth, 0), ndimage.sobel(smooth, 1))
    plain = (np.ptp(rgb, axis=2) < 14) & (light > 150) & (light < 242) & (slope < 14)
    parts, _ = ndimage.label(plain)
    solid = ~np.isin(parts, np.unique(parts[0])) if parts[0].any() else ~plain
    parts, count = ndimage.label(ndimage.binary_opening(solid, iterations=2))
    solid = parts == 1 + np.argmax(ndimage.sum(solid, parts, range(1, count + 1)))
    if bluish := rgb[5, 5, 2] - rgb[5, 5, 0] > 4:  # these pictures have thin lamp posts
        solid = ndimage.binary_propagation(solid, mask=~plain | solid)
    solid = ndimage.binary_fill_holes(ndimage.binary_dilation(solid, iterations=1))
    rows = np.arange(solid.shape[0])[:, None]
    lowest = np.where(solid.any(axis=0), solid.shape[0] - 1 - solid[::-1].argmax(axis=0), 0)
    # The shadow hides the right edge of the plot, so it is the left one mirrored at the front corner.
    left = int(np.flatnonzero(solid.sum(axis=0) > soil)[0]) + 3
    front = left + int(np.argmax(lowest[left:] > lowest.max() - 3)) + 1
    columns = np.arange(solid.shape[1])
    if shape == "cut corners":
        front = solid.shape[1] // 2  # they stand in the middle of the picture
        below = ndimage.median_filter(lowest, 9)
        edge = below[np.clip(np.where(columns > front, 2 * front - columns, columns), left, front)] - soil
    else:
        slant = np.polyfit(np.arange(left + 30, front - 30), lowest[left + 30 : front - 30], 1)
        edge = np.polyval(slant, np.where(columns > front, 2 * front - columns, columns)) - soil
    right = 2 * front - left
    if isinstance(shape, int):
        right = shape
        slant = np.polyfit(np.arange(front + 30, right - 60), lowest[front + 30 : right - 60], 1)
        edge = np.where(columns > front, np.polyval(slant, columns) - soil - 8, edge)
    solid &= (rows <= edge) & (columns >= left) & (columns <= right)
    corner = int(edge[left] + edge[right]) // 2  # the height of the plot's middle
    if shape == "cut corners":
        corner = int(edge[front - 60] - (front - 60 - left) * FLAT)  # the side corners are cut off too
    if bluish:  # a bluish background and its shadow also show between things, as below a crane
        half = (right - left) / 2
        behind = rows < corner - half * FLAT * (1 - np.abs(columns - left - half) / half) - 4
        blue = rgb[..., 2] - rgb[..., 0]
        sky = (light > 214) & (blue > 4) & (blue < 13) | (light > 135) & (blue > 12) & (blue < 42) & (
            rows > corner - half * 0.34
        )
        parts, count = ndimage.label(ndimage.binary_opening(sky & behind & (slope < 40)))
        big = 1 + np.flatnonzero(ndimage.sum(sky, parts, range(1, count + 1)) > 60)
        solid &= ~ndimage.binary_dilation(np.isin(parts, big), iterations=1)
        parts, count = ndimage.label(solid, np.ones((3, 3)))  # drop what no longer hangs together
        solid = parts == 1 + np.argmax(ndimage.sum(solid, parts, range(1, count + 1)))
    alpha = ndimage.gaussian_filter(
        ndimage.binary_erosion(solid, iterations=1 if bluish else 3).astype(float), 1.0
    )
    # Take the colour of edge pixels from further inside, so that no grey rim stays.
    inside = ndimage.binary_erosion(solid, iterations=2 if bluish else 6)
    nearest = ndimage.distance_transform_edt(~inside, return_distances=False, return_indices=True)
    rgb = np.where(inside[..., None], rgb, rgb[nearest[0], nearest[1]])
    top, bottom = np.flatnonzero(solid.any(axis=1))[[0, -1]]
    picture = Image.fromarray(np.dstack([rgb, alpha * 255]).round().astype(np.uint8), "RGBA")
    # Square, with the middle of the plot always at two thirds: the client relies on this.
    side = 2 * max(front - left, right - front) + 1
    start = (left + right) // 2 - side // 2
    box = (start, corner - side * 2 // 3, start + side, corner - side * 2 // 3 + side)
    assert top >= box[1] and bottom <= box[3], (name, top, bottom, box)
    picture = picture.crop(box)
    if isinstance(shape, int):  # a lawn fills the rest of the square plot
        ground = Image.new("RGBA", picture.size)
        middle, half = side * 2 / 3, side * FLAT / 2
        for grow, colour in ((1.0, (169, 166, 156, 255)), (0.95, (104, 134, 66, 255))):
            w, h = side / 2 * grow, half * grow
            ImageDraw.Draw(ground).polygon(
                [
                    (side / 2 - w, middle),
                    (side / 2, middle - h),
                    (side / 2 + w, middle),
                    (side / 2, middle + h),
                ],
                colour,
            )
        picture = Image.alpha_composite(ground, picture)
    wide = 2 * WIDE if name == PICTURES["square"][0] else WIDE  # the town square covers four plots
    return picture.resize((wide, wide), Image.LANCZOS)


if __name__ == "__main__":
    TO.mkdir(parents=True, exist_ok=True)
    for building, (name, soil, shape) in PICTURES.items():
        cut(name, soil, shape).save(TO / f"{building}.png", optimize=True)
