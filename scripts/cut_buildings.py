"""Turns the building pictures in design/buildings into small cut-out pictures for the client:

    python scripts/cut_buildings.py

Removes the grey background, the shadow and the slab of soil below. Needs Pillow, NumPy and SciPy, which the
game itself does not use.
"""

from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).parents[1]
FROM, TO = ROOT / "design/buildings", ROOT / "client-godot/art/buildings"
WIDE = 256  # pixels from the left to the right corner of the plot
PICTURES = {  # building: (picture, pixels of soil to cut off below)
    "housing_district": ("image_3dbe1501.jpg", 32),
    "farm": ("image_46ee5290.jpg", 32),
    "education_center": ("image_767c94a3.jpg", 32),
    "quarry": ("image_a7802556.jpg", 48),
    "water_plant": ("image_ad9c82b.jpg", 32),
    "machine_factory": ("image_d93c5064.jpg", 32),
    "renewable_power": ("image_dafc069b.jpg", 32),
    "timber_mill": ("image_efc1bab1.jpg", 32),
    "iron_mine": ("image_f4e7fc20.jpg", 48),
}


def cut(name: str, soil: int) -> Image.Image:
    rgb = np.asarray(Image.open(FROM / name).convert("RGB")).astype(float)
    light = rgb.mean(axis=2)
    smooth = ndimage.gaussian_filter(light, 1.2)
    slope = np.hypot(ndimage.sobel(smooth, 0), ndimage.sobel(smooth, 1))
    plain = (np.ptp(rgb, axis=2) < 14) & (light > 150) & (light < 242) & (slope < 14)
    parts, _ = ndimage.label(plain)
    solid = ~np.isin(parts, np.unique(parts[0])) if parts[0].any() else ~plain
    parts, count = ndimage.label(ndimage.binary_opening(solid, iterations=2))
    solid = parts == 1 + np.argmax(ndimage.sum(solid, parts, range(1, count + 1)))
    solid = ndimage.binary_fill_holes(ndimage.binary_dilation(solid, iterations=1))
    rows = np.arange(solid.shape[0])[:, None]
    lowest = np.where(solid.any(axis=0), solid.shape[0] - 1 - solid[::-1].argmax(axis=0), 0)
    # The shadow hides the right edge of the plot, so it is the left one mirrored at the front corner.
    left = int(np.flatnonzero(solid.sum(axis=0) > soil)[0]) + 3
    front = left + int(np.argmax(lowest[left:] > lowest.max() - 3)) + 1
    right = 2 * front - left
    columns = np.arange(solid.shape[1])
    slant = np.polyfit(np.arange(left + 30, front - 30), lowest[left + 30 : front - 30], 1)
    edge = np.polyval(slant, np.where(columns > front, 2 * front - columns, columns)) - soil
    solid &= (rows <= edge) & (columns >= left) & (columns <= right)
    corner = int(edge[left])
    alpha = ndimage.gaussian_filter(ndimage.binary_erosion(solid, iterations=3).astype(float), 1.0)
    # Take the colour of edge pixels from further inside, so that no grey rim stays.
    inside = ndimage.binary_erosion(solid, iterations=6)
    nearest = ndimage.distance_transform_edt(~inside, return_distances=False, return_indices=True)
    rgb = np.where(inside[..., None], rgb, rgb[nearest[0], nearest[1]])
    top, bottom = np.flatnonzero(solid.any(axis=1))[[0, -1]]
    picture = Image.fromarray(np.dstack([rgb, alpha * 255]).round().astype(np.uint8), "RGBA")
    # Square, with the corners' height always at two thirds: the client relies on this.
    side = right - left + 1
    box = (left, corner - side * 2 // 3, right + 1, corner - side * 2 // 3 + side)
    assert top >= box[1] and bottom <= box[3], (name, top, bottom, box)
    return picture.crop(box).resize((WIDE, WIDE), Image.LANCZOS)


if __name__ == "__main__":
    TO.mkdir(parents=True, exist_ok=True)
    for building, (name, soil) in PICTURES.items():
        cut(name, soil).save(TO / f"{building}.png", optimize=True)
