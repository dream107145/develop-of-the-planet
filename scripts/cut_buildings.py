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
# building: (picture, pixels of soil to cut off, shape of the plot, or its right corner if one side is longer,
# or for plots with cut corners the height of their middle, half their width, how flat they look
# and how far from the edge the background still shows between things)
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
    "park": ("park.jpg", 24, (600, 468, 0.488, 60)),
    "construction": ("image_3cc7b6a6.jpg", 40, (582, 464, 0.523, 12)),
    "transport_terminal": ("image_f58d9cce.jpg", 40, (582, 464, 0.523, 4)),
    "car_park": ("image_e3edcb19.jpg", 40, (582, 464, 0.523, 60)),
    "square": ("image_ebcc433b.jpg", 40, (582, 464, 0.523, 60)),
}


def cut(name: str, soil: int, shape: str | int | tuple) -> Image.Image:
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
    if isinstance(shape, tuple):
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
    if isinstance(shape, tuple):
        corner, half, flat, reach = shape  # the side corners are cut off too
        left, right = front - half, front + half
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
    if isinstance(shape, tuple):
        # Behind the plot the background also shows between leaves and rails. Take it out of the colours.
        far = np.flatnonzero(~ndimage.binary_dilation(solid, iterations=60).ravel()[::97]) * 97
        rows_, columns_ = np.divmod(far, solid.shape[1])
        plane = np.column_stack([rows_, columns_, np.ones(far.size)])
        original = np.asarray(Image.open(FROM / name).convert("RGB")).astype(float)
        slope_ = np.linalg.lstsq(plane, original.reshape(-1, 3)[far], rcond=None)[0]
        behind_plot = rows < corner - flat * np.maximum(half - np.abs(columns - front), 0) + 6
        sky = rows[..., None] * slope_[0] + columns[None, :, None] * slope_[1] + slope_[2]
        cover = np.clip((np.abs(original - sky).max(axis=2) - 14) / 60, 0, 1)
        clear = (original - sky * (1 - cover[..., None])) / np.maximum(cover, 0.05)[..., None]
        near = ndimage.binary_dilation(solid, iterations=3)
        behind_plot &= ndimage.binary_dilation(~solid, iterations=reach)
        rgb = np.where(behind_plot[..., None], np.clip(clear, 0, 255), rgb)
        alpha = np.where(behind_plot, cover * near, alpha)
    top, bottom = np.flatnonzero(solid.any(axis=1))[[0, -1]]
    picture = Image.fromarray(np.dstack([rgb, alpha * 255]).round().astype(np.uint8), "RGBA")
    if isinstance(shape, tuple):  # the client sees the ground a little steeper
        picture = picture.resize((picture.width, round(picture.height * FLAT / flat)), Image.LANCZOS)
        corner, top, bottom = (round(v * FLAT / flat) for v in (corner, top, bottom))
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
    wide = 2 * WIDE if name == PICTURES["square"][0] else WIDE  # the middle of the town is drawn larger
    return picture.resize((wide, wide), Image.LANCZOS)


def bridge() -> Image.Image:
    """The bridge bends in its picture. Every column is moved and stretched until it is straight."""
    rgb = np.asarray(Image.open(FROM / "image_b5ae6970.jpg").convert("RGB")).astype(float)
    light = rgb.mean(axis=2)
    # The upper edge of both railings, from left to right, as seen in the picture
    far = [
        (183, 147),
        (250, 172),
        (330, 206),
        (510, 278),
        (620, 342),
        (720, 408),
        (850, 545),
        (900, 600),
        (965, 745),
    ]
    near = [(57, 222), (130, 243), (200, 282), (390, 362), (560, 466), (680, 598), (740, 720), (772, 805)]
    columns = np.arange(1024)
    upper = np.interp(columns, *zip(*far, strict=True))
    lower = np.interp(columns, *zip(*near, strict=True))
    first, last = 222, 655  # the part between the heavy ends
    out = np.zeros((1400, last - first, 4))
    # The background and the shadow on it are bluish, the bridge is not
    blue = rgb[..., 2] - rgb[..., 0]
    empty = (blue > 0) & (np.ptp(rgb, axis=2) < 50) & (light > 125)
    below = (
        np.arange(1024)[:, None] > lower + 40
    )  # there the light and the shadow on the background are stronger
    empty |= below & ((light > 200) | (blue > 8) & (light > 95))
    parts, _ = ndimage.label(ndimage.binary_opening(empty, iterations=1))
    outside = ndimage.binary_propagation(parts == parts[5, 5], mask=empty)
    edge = ndimage.binary_dilation(outside, iterations=2)
    solid = ndimage.binary_opening(~edge, iterations=2)
    parts, count = ndimage.label(solid)
    solid = parts == 1 + np.argmax(ndimage.sum(solid, parts, range(1, count + 1)))
    solid = ndimage.binary_propagation(solid, mask=~outside, structure=np.ones((3, 3)))
    cover = ndimage.gaussian_filter(solid.astype(float), 0.7)
    for n, x in enumerate(columns[first:last]):
        target = 200 + n * FLAT * BRIDGE_LONG / (last - first)
        middle = np.arange(1400)
        a, b = upper[x], lower[x]
        height = BRIDGE_WIDE * FLAT * 2
        source = np.where(
            middle < target,
            a + middle - target,
            np.where(
                middle < target + height,
                a + (middle - target) * (b - a) / height,
                b + middle - target - height,
            ),
        )
        good = (source >= 0) & (source < 1023)
        s = np.clip(source, 0, 1022)
        low, part = s.astype(int), (s % 1)[:, None]
        out[:, n, :3] = rgb[low, x] * (1 - part) + rgb[low + 1, x] * part
        out[:, n, 3] = 255 * good * cover[low, x]
        deck = (middle > target + 4) & (middle < target + height + 26)
        out[deck, n, 3] = 255
    picture = Image.fromarray(out.round().astype(np.uint8), "RGBA").resize((BRIDGE_LONG, 1400), Image.LANCZOS)
    return picture.crop(picture.getbbox())


BRIDGE_LONG, BRIDGE_WIDE = 560, 118  # pixels from left to right along the bridge, and across it


if __name__ == "__main__":
    TO.mkdir(parents=True, exist_ok=True)
    for building, (name, soil, shape) in PICTURES.items():
        cut(name, soil, shape).save(TO / f"{building}.png", optimize=True)
    bridge().save(TO / "bridge.png", optimize=True)
