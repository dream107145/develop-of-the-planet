"""Draws generated planets as one PNG, to compare seeds: python scripts/render_map.py out.png 1 2 3 4

Needs Pillow, which the game itself does not use.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parents[1] / "server"))
from app.domain.geography import PlanetMap, generate_map  # noqa: E402

KINDS = ["forest", "fuel", "iron", "stone"]
GROUND = {
    "~": (18, 45, 78), "-": (30, 72, 108), "g": (112, 143, 82), "f": (58, 98, 62), "d": (201, 174, 118),
    "h": (138, 128, 92), "m": (126, 116, 108), "s": (226, 232, 236),
}  # fmt: skip
MARK = {"forest": (40, 200, 80), "fuel": (20, 20, 20), "iron": (200, 80, 50), "stone": (225, 225, 225)}


def draw(m: PlanetMap, width: int) -> Image.Image:
    k = width / m.width
    size = (width, round(m.height * k))
    cells = Image.new("RGB", (m.columns, m.rows))
    cells.putdata([GROUND[t] for t in m.terrain])
    ground = cells.resize(size, Image.BICUBIC)
    sea = Image.new("RGB", (m.columns, m.rows))
    sea.putdata([GROUND[t] if t in "~-" else GROUND["-"] for t in m.terrain])
    picture = sea.resize(size, Image.BICUBIC)
    mask = Image.new("L", size)
    for s in m.sites:
        ImageDraw.Draw(mask).polygon([(x * k, y * k) for x, y in s.border], fill=255)
    picture.paste(ground, mask=mask)
    pen = ImageDraw.Draw(picture)
    for s in m.sites:
        pen.line([(x * k, y * k) for x, y in s.border], fill=(20, 30, 40), width=2)
        for kind, (x, y) in s.deposit_places.items():
            spot = [x * k - 4, y * k - 4, x * k + 4, y * k + 4]
            pen.ellipse(spot, fill=MARK[kind], outline=(255, 255, 255))
        x, y = s.center
        pen.text((x * k, y * k), f"{s.name}\n{s.profile}", fill=(255, 255, 255), anchor="mm", align="center")
    return picture


if __name__ == "__main__":
    pictures = [draw(generate_map(int(seed), 48, KINDS, 3), 1000) for seed in sys.argv[2:]]
    columns = 2 if len(pictures) > 1 else 1
    high = pictures[0].height
    sheet = Image.new("RGB", (1000 * columns, high * -(-len(pictures) // columns)))
    for n, picture in enumerate(pictures):
        sheet.paste(picture, (1000 * (n % columns), high * (n // columns)))
    sheet.save(sys.argv[1])
