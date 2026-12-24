"""Renders the cars, vans, trucks and buses of the towns into one picture for the client:

    python scripts/draw_vehicles.py

One row for each vehicle and one column for each of 16 directions, seen as the building pictures are.
Needs Pillow and NumPy, which the game itself does not use.
"""

from pathlib import Path

import numpy as np
from PIL import Image

TO = Path(__file__).parents[1] / "client-godot/art/vehicles.png"
FLAT = 0.56  # as in the client
CELL, SCALE, FINE = 128, 10.0, 3  # pixels of a picture, pixels for a map unit, finer steps while drawing
MIDDLE = 74  # the row of the picture where the middle of the vehicle stands on the ground
TURNS = 16
UP = 0.7071 * np.sqrt(1 - FLAT**2)  # how high one unit of height looks
SUN = np.array([0.52, -0.22, 0.83]) / np.linalg.norm([0.52, -0.22, 0.83])
VIEW = np.array([-1, -1, -FLAT / UP]) / np.linalg.norm([-1, -1, -FLAT / UP])
PAINT, GLASS, TYRE, RIM, LAMP, TAIL, TRIM, BOX, ROOF, BAND, SIGN = range(11)
LONG = {"sedan": 3.95, "taxi": 3.95, "suv": 3.95, "van": 4.95, "truck": 5.95, "bus": 7.85}  # half the length
# (shape, paint, second colour), from the first row to the last; the client knows this order
VEHICLES = [
    ("sedan", "#e9edf0", None),
    ("sedan", "#c23a2c", None),
    ("sedan", "#2c5f9f", None),
    ("sedan", "#30353b", None),
    ("suv", "#d99a2b", None),
    ("suv", "#4f7d6d", None),
    ("suv", "#aeb6bd", None),
    ("taxi", "#f2bd2c", "#fff3c4"),
    ("van", "#f0f2f2", "#2aa79b"),
    ("truck", "#d8662c", "#e8e6df"),
    ("bus", "#f3f5f4", "#21a99c"),
    ("bus", "#d8402f", "#f4ead8"),
]


def polygon(x, z, points):
    """Distance to the edge of a side view, below zero inside."""
    far = np.full(x.shape, 1e9)
    inside = np.zeros(x.shape, bool)
    for (ax, az), (bx, bz) in zip(points, points[1:] + points[:1], strict=True):
        ex, ez = bx - ax, bz - az
        t = np.clip(((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez), 0, 1)
        far = np.minimum(far, (x - ax - ex * t) ** 2 + (z - az - ez * t) ** 2)
        if az != bz:
            inside ^= ((az > z) != (bz > z)) & (x < ex * (z - az) / ez + ax)
    return np.where(inside, -1, 1) * np.sqrt(far)


def solid(p, points, half, soft, lean=0.0, foot=0.0, nose=0.0):
    """A side view with a width. It gets narrower with height (lean) and towards both ends (nose)."""
    x, y, z = p
    flat = polygon(x, z, points) + soft
    wide = np.abs(y) - (half - lean * np.maximum(z - foot, 0) - nose * x**4) + soft
    return np.minimum(np.maximum(flat, wide), 0) + np.hypot(np.maximum(flat, 0), np.maximum(wide, 0)) - soft


def slab(x0, x1, z0, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def wheels(p, places, half, size=0.68):
    x, y, z = p
    far = np.full(x.shape, 1e9)
    for at in places:
        far = np.minimum(far, np.hypot(x - at, z - size) - size)
    return np.maximum(far, np.maximum(np.abs(y) - half, half - 0.7 - np.abs(y)))


def arches(p, body, places, half, size=0.68):
    x, y, z = p
    for at in places:
        hole = np.maximum(np.hypot(x - at, z - size) - size * 1.16, half - 0.6 - np.abs(y))
        body = np.maximum(body, -hole)
    return body


def parts(shape, p):
    """The distance to each part of the vehicle; the first number says what it is."""
    if shape in ("sedan", "taxi"):
        low = [(-3.8, 0.45), (3.75, 0.4), (3.85, 0.95), (3.5, 1.3), (1.6, 1.58), (-2.7, 1.62), (-3.8, 1.45)]
        high = [(-3.0, 1.45), (1.9, 1.45), (0.7, 2.55), (-1.6, 2.6)]
        at = (-2.3, 2.35)
        found = [(PAINT, arches(p, solid(p, low, 1.72, 0.22, nose=0.0011), at, 1.72, 0.6))]
        found += [(GLASS, solid(p, high, 1.55, 0.18, 0.24, 1.45)), (TYRE, wheels(p, at, 1.66, 0.6))]
        if shape == "taxi":
            found.append((SIGN, solid(p, slab(-0.75, -0.15, 2.5, 3.0), 0.65, 0.08)))
        return found
    if shape == "suv":
        low = [(-3.75, 0.55), (3.65, 0.5), (3.8, 1.1), (3.5, 1.6), (1.8, 1.85), (-3.7, 1.9)]
        high = [(-3.6, 1.7), (2.2, 1.7), (1.2, 2.95), (-3.2, 3.0)]
        at = (-2.3, 2.3)
        rails = np.maximum(solid(p, slab(-2.7, 0.7, 2.95, 3.12), 1.2, 0.05), 1.05 - np.abs(p[1]))
        found = [(PAINT, arches(p, solid(p, low, 1.8, 0.22, nose=0.0010), at, 1.8, 0.7))]
        return found + [
            (GLASS, solid(p, high, 1.68, 0.2, 0.2, 1.7)),
            (TYRE, wheels(p, at, 1.74, 0.7)),
            (TRIM, rails),
        ]
    if shape == "van":
        low = [(-4.8, 0.55), (4.6, 0.5), (4.8, 1.1), (4.5, 1.85), (3.6, 2.15), (2.4, 3.85), (-4.8, 3.95)]
        at = (-3.0, 3.1)
        body = arches(p, solid(p, low, 1.9, 0.25, 0.06, 1.8, 0.0003), at, 1.9)
        return [(PAINT, body), (TYRE, wheels(p, at, 1.84))]
    if shape == "truck":
        cab = [(2.6, 0.6), (5.6, 0.55), (5.75, 1.9), (5.1, 3.9), (2.6, 3.9)]
        at = (-4.0, -2.4, 4.2)
        found = [(PAINT, arches(p, solid(p, cab, 1.9, 0.22, 0.05, 1.9), at, 1.9, 0.78))]
        found += [
            (BOX, solid(p, slab(-5.8, 2.3, 1.45, 4.7), 2.0, 0.08)),
            (TRIM, solid(p, slab(-5.6, 3, 0.85, 1.4), 1.2, 0.05)),
        ]
        return found + [(TYRE, wheels(p, at, 1.88, 0.78))]
    at = (-4.6, 4.7)
    long = [(-7.6, 0.55), (7.5, 0.5), (7.7, 1.6), (7.35, 4.55), (-7.5, 4.6)]
    found = [
        (PAINT, arches(p, solid(p, long, 2.05, 0.35, 0.03, 2.0), at, 2.05, 0.82)),
        (TYRE, wheels(p, at, 1.98, 0.82)),
    ]
    for box in (slab(-6.2, -3.2, 4.4, 5.05), slab(1.2, 3.6, 4.4, 4.95)):
        found.append((ROOF, solid(p, box, 1.25, 0.14)))
    return found


def between(a, low, high):
    return (a > low) & (a < high)


def details(shape, kind, p, n):
    """Windows, lamps, doors and stripes, painted onto the parts."""
    x, y, z = p
    side, front, back = np.abs(n[1]) > 0.7, n[0] > 0.45, n[0] < -0.6
    was = kind.copy()
    paint = was == PAINT
    if shape in ("sedan", "taxi", "suv"):
        tall = shape == "suv"
        top = 2.78 if tall else 2.42
        glass = was == GLASS
        kind[glass & (z > top)] = PAINT  # the roof
        for post in (-0.35, -2.3) if tall else (-0.45,):
            kind[glass & side & (np.abs(x - post) < 0.1)] = PAINT
        lamp = paint & (np.abs(y) > 0.8) & between(z, 0.85, 1.5 if tall else 1.3)
        kind[lamp & (x > 3.3)] = LAMP
        kind[lamp & (x < -3.5)] = TAIL
        kind[paint & (x > 3.55) & (np.abs(y) < 0.75) & between(z, 0.55, 1.05)] = TRIM
        kind[paint & side & (z < 0.62)] = TRIM
        for seam in (1.35, -0.45, -1.75):
            kind[paint & side & (z > 0.7) & (np.abs(x - seam) < 0.045)] = TRIM
        if shape == "taxi":
            kind[paint & side & between(z, 1.05, 1.32) & (np.floor(x / 0.3) % 2 == 0) & (np.abs(x) < 2.4)] = (
                TRIM
            )
    elif shape == "van":
        kind[paint & (n[0] > 0.4) & between(z, 2.2, 3.65) & (np.abs(y) < 1.6)] = GLASS
        kind[paint & side & between(z, 2.15, 3.2) & between(x, 1.35, 3.25 - (z - 2.15) * 0.6)] = GLASS
        kind[paint & side & between(z, 1.35, 1.85) & (x < 3.6)] = BAND
        kind[paint & side & between(z, 0.7, 3.5) & (np.abs(np.abs(x + 1) - 2.1) < 0.05)] = TRIM
        kind[paint & (x > 4.3) & (np.abs(y) > 1.0) & between(z, 1.05, 1.6)] = LAMP
        kind[paint & back & (x < -4.4) & (np.abs(y) > 1.35) & between(z, 1.1, 2.4)] = TAIL
        kind[paint & back & (np.abs(y) < 0.05)] = TRIM
        kind[paint & (z < 0.75)] = TRIM
    elif shape == "truck":
        kind[paint & front & between(z, 2.15, 3.5) & (np.abs(y) < 1.65)] = GLASS
        kind[paint & side & between(z, 2.15, 3.35) & between(x, 3.4, 4.95 - (z - 2.15) * 0.3)] = GLASS
        kind[paint & front & (np.abs(y) > 1.05) & between(z, 0.95, 1.4)] = LAMP
        kind[paint & front & (np.abs(y) < 0.95) & between(z, 0.9, 1.75)] = TRIM
        kind[paint & (z < 0.8)] = TRIM
        box = was == BOX
        kind[box & side & between(z, 1.9, 2.35)] = PAINT
        kind[box & back & (np.abs(y) < 0.05)] = TRIM
        kind[box & back & (np.abs(y) > 1.5) & (z < 1.95)] = TAIL
    else:
        band = between(z, 2.15, 3.75)
        kind[paint & side & band & (np.abs(x) < 7.0) & (np.abs((x + 7) % 2 - 1) < 0.9)] = GLASS
        kind[paint & front & between(z, 1.75, 3.9) & (np.abs(y) < 1.75)] = GLASS
        kind[paint & front & between(z, 4.0, 4.4) & (np.abs(y) < 1.3)] = SIGN
        kind[paint & back & between(z, 2.5, 3.8) & (np.abs(y) < 1.5)] = GLASS
        kind[paint & side & between(z, 1.25, 1.85)] = BAND
        doors = paint & (n[1] > 0.7) & between(z, 0.75, 3.75) & (between(x, 5.6, 7.0) | between(x, -0.9, 0.9))
        kind[doors] = GLASS
        kind[doors & ((np.abs(x - 6.3) < 0.06) | (np.abs(x) < 0.06))] = TRIM
        kind[paint & front & (x > 7) & (np.abs(y) > 1.2) & between(z, 0.95, 1.4)] = LAMP
        kind[paint & back & (x < -7) & (np.abs(y) > 1.45) & between(z, 1.0, 2.0)] = TAIL
        kind[paint & (z < 0.75)] = TRIM
        kind[paint & (n[2] > 0.8)] = ROOF
    hub = (was == TYRE) & side
    size, at = {
        "suv": (0.7, (-2.3, 2.3)),
        "van": (0.68, (-3.0, 3.1)),
        "truck": (0.78, (-4.0, -2.4, 4.2)),
        "bus": (0.82, (-4.6, 4.7)),
    }.get(shape, (0.6, (-2.3, 2.35)))
    for middle in at:
        kind[hub & (np.hypot(x - middle, z - size) < size * 0.6)] = RIM
    return kind


def nearest(shape, p):
    return np.min([far for _, far in parts(shape, p)], axis=0)


def crossing(shape, start, way, more=0.0):
    """Where rays enter and leave the box around a vehicle. A ray that misses it leaves before it enters."""
    size = np.array([LONG[shape] + more, 2.1 + more, 2.65])[:, None]
    middle = np.array([0, 0, 2.6])[:, None]
    slope = np.where(np.abs(way) < 1e-6, 1e-6, way)[:, None]
    one, two = (middle - size - start) / slope, (middle + size - start) / slope
    return np.minimum(one, two).max(0), np.maximum(one, two).min(0)


def look(job):
    """What is seen of a shape from one direction: the material, the light and the shadow in every point."""
    shape, turn = job
    many = CELL * FINE
    row, col = np.mgrid[0:many, 0:many]
    sx = ((col + 0.5) / FINE - CELL / 2) / SCALE
    sy = ((row + 0.5) / FINE - MIDDLE) / SCALE
    a = 2 * np.pi * turn / TURNS
    into = np.array(
        [[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]]
    )  # from the plan to the vehicle
    ground = into @ np.stack([sx + sy / FLAT, sy / FLAT - sx, np.zeros_like(sx)]).reshape(3, -1)
    ray, sun = into @ VIEW, into @ SUN
    gone, most = crossing(shape, ground, ray)
    p = ground
    busy = np.flatnonzero(gone < most)
    hit = np.zeros(p.shape[1], bool)
    for _ in range(70):
        far = nearest(shape, p[:, busy] + ray[:, None] * gone[busy])
        hit[busy[far < 0.01]] = True
        gone[busy] += far * 0.95
        busy = busy[(far >= 0.01) & (gone[busy] < most[busy])]
        if not busy.size:
            break
    q = (p + ray[:, None] * gone)[:, hit]
    n = np.stack([nearest(shape, q + e[:, None]) - nearest(shape, q - e[:, None]) for e in np.eye(3) * 0.02])
    n /= np.linalg.norm(n, axis=0) + 1e-9
    found = parts(shape, q)
    kind = np.array([k for k, _ in found])[np.argmin([far for _, far in found], axis=0)]
    kind = details(shape, kind, q, n)
    shade = np.ones(ground.shape[1])  # how much sun reaches the ground; soft at the edges
    way, most = crossing(shape, ground, sun, 0.5)
    way = np.maximum(way, 0.05)
    busy = np.flatnonzero((way < most) & ~hit)
    for _ in range(30):
        far = nearest(shape, ground[:, busy] + sun[:, None] * way[busy])
        shade[busy] = np.minimum(shade[busy], np.clip(0.5 + 2.2 * far / (way[busy] * 0.35 + 0.3), 0, 1))
        way[busy] += np.clip(far, 0.15, 1.0)
        busy = busy[(way[busy] < most[busy]) & (shade[busy] > 0)]
        if not busy.size:
            break
    close = np.zeros(ground.shape[1])
    near = np.flatnonzero((np.abs(ground[0]) < LONG[shape] + 1) & (np.abs(ground[1]) < 3.1) & ~hit)
    close[near] = np.clip(1 - nearest(shape, ground[:, near]), 0, 1) ** 2
    shadow = 1 - (1 - 0.42 * (1 - shade)) * (1 - 0.35 * close)
    normal = into.T @ n
    mirror = VIEW[:, None] - 2 * (VIEW @ normal) * normal
    return hit, kind, normal, mirror, q[2], shadow


def rgb(code):
    return np.array([int(code[i : i + 2], 16) for i in (1, 3, 5)]) / 255


def shaded(seen, paint, second):
    hit, kind, n, mirror, height, shadow = seen
    looks = {
        PAINT: rgb(paint),
        GLASS: rgb("#1d2f3d"),
        TYRE: rgb("#1b1d20"),
        RIM: rgb("#b9c0c6"),
        LAMP: rgb("#fff6d8"),
        TAIL: rgb("#e0281c"),
        TRIM: rgb("#22272c"),
        BOX: rgb(second or paint),
        ROOF: rgb("#d5dadd"),
        BAND: rgb(second or paint),
        SIGN: rgb("#ffd66b"),
    }
    base = np.zeros((kind.size, 3))
    for k, color in looks.items():
        base[kind == k] = color
    sun = np.clip(SUN @ n, 0, None)
    light = 0.55 + 0.1 * n[2] + 0.46 * sun
    light *= 0.78 + 0.22 * np.clip(height / 1.4, 0, 1)
    bright = np.isin(kind, [LAMP, TAIL, SIGN])
    light[bright] = np.maximum(light[bright], 1.0)
    color = base * light[:, None]
    sky = np.clip(mirror[2] * 0.6 + 0.45, 0, 1)[:, None] * rgb("#bfdcec")
    shine = np.select([kind == GLASS, np.isin(kind, [PAINT, BAND])], [0.42, 0.10], 0.0)[:, None]
    color = color * (1 - shine) + sky * shine
    spark = np.clip(SUN @ mirror, 0, 1) ** 38
    color += (spark * np.select([kind == GLASS, np.isin(kind, [PAINT, BAND, RIM])], [0.8, 0.45], 0.05))[
        :, None
    ]
    many = CELL * FINE
    whole = np.zeros((many * many, 4))
    whole[:, 3] = np.where(shadow > 0.01, shadow, 0)
    whole[hit, :3] = np.clip(color, 0, 1)
    whole[hit, 3] = 1
    whole[:, :3] *= whole[:, 3:]
    small = whole.reshape(CELL, FINE, CELL, FINE, 4).mean((1, 3))
    small[..., :3] /= np.maximum(small[..., 3:], 1e-6)
    return Image.fromarray((small * 255 + 0.5).astype(np.uint8), "RGBA")


def main() -> None:
    jobs = [(shape, turn) for shape in dict.fromkeys(v[0] for v in VEHICLES) for turn in range(TURNS)]
    seen = {job: look(job) for job in jobs}
    sheet = Image.new("RGBA", (CELL * TURNS, CELL * len(VEHICLES)))
    for row, (shape, paint, second) in enumerate(VEHICLES):
        for turn in range(TURNS):
            sheet.paste(shaded(seen[shape, turn], paint, second), (turn * CELL, row * CELL))
    sheet.save(TO, optimize=True)
    print(TO.name, sheet.size, TO.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
