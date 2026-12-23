"""Generates a planet's map from a seed: continents, equal countries, terrain and what each country has.

The map is a flat rectangle of hexagonal cells. Continents never reach its edge. Every cell corner and edge
is moved once and then shared by all its neighbours, so borders look natural and still fit without gaps.
The same seed always gives the same map.
"""

import heapq
import random
from dataclasses import dataclass
from itertools import combinations, pairwise

from .errors import RuleError

CELLS = 60  # land cells per country
SCALE = 4  # V3-024: players see the land this many times wider and higher than it is stored
HALF_WIDTH, QUARTER = 26, 15  # of a cell; a cell is 2 x HALF_WIDTH wide and rows are 3 x QUARTER apart
AREA_TOLERANCE = 0.05  # doc 16: usable land within 5%
SEA, SHALLOWS, GRASS, FOREST, DESERT, HILLS, MOUNTAIN, SNOW = "~-gfdhms"

FITTING = {"forest": FOREST, "iron": MOUNTAIN + HILLS, "stone": MOUNTAIN + HILLS, "fuel": DESERT + GRASS}
EXTRACTORS = ("timber_mill", "quarry", "iron_mine", "fuel_works")
PROFILES = {  # per mille quality inside doc 15 limits; starter farms always cover their needs
    "plains": {"farm": (1100, 1200), "timber_mill": (900, 1050), "*": (800, 950)},
    "mountain": {"farm": (1000, 1050), "timber_mill": (800, 950), "*": (1050, 1200)},
    "coast": {"farm": (1000, 1100), "timber_mill": (1050, 1200), "*": (900, 1050)},
}
STARTS = "Al Ar Bel Bren Cal Cor Dal Dor El Fen Gal Hal Ist Jor Kal Kes Lor Mar Mer Nor Ol Or Pel Quor "
STARTS += "Ren Ros Sel Sol Tal Tor Ul Val Ver Vor Wes Yor Zan"
MIDDLES = ["", "", "a", "e", "i", "o", "an", "en", "ar", "er", "or"]
ENDS = "dale dor dria gard haven lund mark mere mont nia ria stad tal thia vale via wick wyn".split()


@dataclass(frozen=True)
class Site:
    slot: int
    name: str
    profile: str
    position: int  # place on the trade ring, west to east
    quality: dict[str, int]
    deposits: tuple[str, ...]
    neighbors: tuple[int, ...]
    coastal: bool
    border: tuple[tuple[int, int], ...]  # a closed ring: the last point equals the first
    center: tuple[int, int]
    deposit_places: dict[str, tuple[int, int]]

    @property
    def area(self) -> float:
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in pairwise(self.border))) / 2


@dataclass(frozen=True)
class PlanetMap:
    width: int
    height: int
    columns: int
    rows: int
    terrain: str  # one letter per cell, row by row
    elevation: tuple[int, ...]  # 0 to 99 per cell, 0 for sea
    sites: tuple[Site, ...]


def location(rng: random.Random, profile: str) -> dict[str, int]:
    """Resource quality for one country of a profile."""
    table = PROFILES[profile]
    quality = {b: rng.randint(*table.get(b, table["*"])) for b in ("farm", *EXTRACTORS)}
    quality["renewable_power"] = rng.randint(900, 1200)
    return quality


class _Retry(Exception):
    """This layout cannot be completed; try the next one."""


class _Grid:
    def __init__(self, columns: int, rows: int):
        self.columns, self.rows = columns, rows
        self.near = {}
        for cell in range(columns * rows):
            r, c = divmod(cell, columns)
            shift = r % 2
            around = [(r, c - 1), (r, c + 1)]
            around += [(r + d, c - 1 + shift + i) for d in (-1, 1) for i in (0, 1)]
            self.near[cell] = [y * columns + x for y, x in around if 0 <= y < rows and 0 <= x < columns]

    def middle(self, cell: int) -> tuple[int, int]:
        r, c = divmod(cell, self.columns)
        return HALF_WIDTH * (2 * c + r % 2 + 1), QUARTER * (3 * r + 2)

    def corners(self, cell: int) -> list[tuple[int, int]]:
        x, y = self.middle(cell)
        w, h = HALF_WIDTH, QUARTER
        right, left = [(x + w, y - h), (x + w, y + h)], [(x - w, y + h), (x - w, y - h)]
        return [(x, y - 2 * h), *right, (x, y + 2 * h), *left]

    def steps_from(self, sources, allowed=None) -> dict[int, int]:
        """Cell distance from the nearest source."""
        steps, queue = dict.fromkeys(sources, 0), list(sources)
        for cell in queue:
            for n in self.near[cell]:
                if n not in steps and (allowed is None or n in allowed):
                    steps[n] = steps[cell] + 1
                    queue.append(n)
        return steps


def _noise(rng: random.Random, columns: int, rows: int, size: int) -> list[float]:
    """Smooth random hills between 0 and 1, about `size` cells across, with finer detail on top."""
    total, weight, amplitude = [0.0] * (columns * rows), 0.0, 1.0
    while size >= 2:
        w = columns // size + 2
        knots = [[rng.random() for _ in range(w)] for _ in range(rows // size + 2)]
        for cell in range(columns * rows):
            r, c = divmod(cell, columns)
            (i, y), (j, x) = divmod(r, size), divmod(c, size)
            y, x = y / size, x / size
            y, x = y * y * (3 - 2 * y), x * x * (3 - 2 * x)
            top = knots[i][j] * (1 - x) + knots[i][j + 1] * x
            low = knots[i + 1][j] * (1 - x) + knots[i + 1][j + 1] * x
            total[cell] += amplitude * (top * (1 - y) + low * y)
        weight, amplitude, size = weight + amplitude, amplitude / 2, size // 2
    return [v / weight for v in total]


def _continent_sizes(rng: random.Random, slots: int) -> list[int]:
    """Split the countries over continents of 4 to 12, largest first."""
    sizes, left = [], slots
    while left:
        size = left if left <= 7 else rng.randint(4, min(12, left - 4))
        sizes.append(size)
        left -= size
    return sorted(sizes, reverse=True)


def _grow_continents(rng, grid: _Grid, sizes: list[int]) -> list[set[int]]:
    rough = _noise(rng, grid.columns, grid.rows, 9)

    def slow(cell: int) -> float:
        """Cost of growing over a cell. Rough ground makes bays, and the map edge is avoided."""
        r, c = divmod(cell, grid.columns)
        edge = min(r, grid.rows - 1 - r, c, grid.columns - 1 - c)
        return 0.4 + 45 * rough[cell] ** 4 + 1.5 * max(0, 9 - edge)

    taken: set[int] = set()
    continents = []
    for size in sizes:
        target = size * CELLS
        room = {
            cell
            for cell in range(grid.columns * grid.rows)
            if 3 <= cell % grid.columns < grid.columns - 3 and 2 <= cell // grid.columns < grid.rows - 2
        }
        room -= set(c for c, d in grid.steps_from(taken).items() if d <= 2) if taken else set()
        if not room:
            raise _Retry
        # Start where there is the most space among a few random places.
        blocked = [c for c in grid.near if c not in room]
        space = grid.steps_from(blocked)
        options = rng.sample(sorted(room), min(12, len(room)))
        start = max(options, key=lambda c: (space[c], c))
        cells, heap, done = [], [(0.0, start)], set()
        while heap and len(cells) < target:
            cost, cell = heapq.heappop(heap)
            if cell in done:
                continue
            done.add(cell)
            cells.append(cell)
            for n in grid.near[cell]:
                if n in room and n not in done:
                    heapq.heappush(heap, (cost + slow(n), n))
        if len(cells) < target:
            raise _Retry
        while True:  # turn enclosed lakes into land and give up the newest coast in exchange
            land = set(cells)
            open_sea = grid.steps_from([0], allowed=set(grid.near) - land)
            lakes = set(grid.near) - land - set(open_sea) - taken
            if len(land) + len(lakes) <= target + size:
                break
            cells.pop()
        land |= lakes
        if len(land) < target - size:
            raise _Retry
        continents.append(land)
        taken |= land
    return continents


def _tree(rng, grid: _Grid, cells: set[int]) -> tuple[list[int], dict[int, int]]:
    """A random spanning tree as (cells from the root outwards, parent of each cell)."""
    root = rng.choice(sorted(cells))
    heap, parent, order = [(0.0, root, root)], {}, []
    while heap:
        _, cell, source = heapq.heappop(heap)
        if cell in parent:
            continue
        parent[cell] = source
        order.append(cell)
        for n in grid.near[cell]:
            if n in cells and n not in parent:
                heapq.heappush(heap, (rng.random(), n, cell))
    return order, parent


def _rim(grid: _Grid, part: set[int]) -> int:
    return sum(n not in part for cell in part for n in grid.near[cell])


def _divide(rng, grid: _Grid, land: set[int], count: int) -> list[set[int]]:
    """Cut a continent into `count` connected countries of about CELLS cells, preferring compact shapes."""
    parts, rest = [], set(land)
    for left in range(count - 1, 0, -1):
        best = None
        for attempt in range(200):
            order, parent = _tree(rng, grid, rest)
            size = dict.fromkeys(order, 1)
            for cell in reversed(order[1:]):
                size[parent[cell]] += size[cell]
            for top in order[1:]:
                others = len(rest) - size[top]
                if abs(size[top] - CELLS) <= 1 and abs(others - left * CELLS) <= left:
                    part = {top}
                    for cell in order:
                        if parent[cell] in part:
                            part.add(cell)
                    score = _rim(grid, part) + _rim(grid, rest - part) / 2
                    if best is None or score < best[0]:
                        best = (score, part)
            if best and attempt >= 40:
                break
        if best is None:
            raise _Retry
        parts.append(best[1])
        rest = rest - best[1]
    return [*parts, rest]


class _Outline:
    """Moves each corner and edge once, so both sides of a border use the same points."""

    def __init__(self, rng: random.Random, grid: _Grid):
        self.grid, self.corner, self.bend = grid, {}, {}
        for cell in grid.near:
            ring = grid.corners(cell)
            for x, y in ring:
                if (x, y) not in self.corner:
                    self.corner[x, y] = (x + rng.randint(-8, 8), y + rng.randint(-8, 8))
            for a, b in pairwise([*ring, ring[0]]):
                key = (min(a, b), max(a, b))
                if key not in self.bend:
                    self.bend[key] = (rng.randint(-5, 5), rng.randint(-5, 5))

    def ring(self, part: set[int]) -> tuple[tuple[int, int], ...]:
        edges = set()
        for cell in part:
            ring = self.grid.corners(cell)
            edges.update(pairwise([*ring, ring[0]]))
        after = {a: b for a, b in edges if (b, a) not in edges}  # an inner edge appears in both directions
        start = min(after)
        points, corner = [], start
        for _ in range(len(after)):
            following = after[corner]
            (ax, ay), (bx, by) = self.corner[corner], self.corner[following]
            dx, dy = self.bend[min(corner, following), max(corner, following)]
            points += [(ax, ay), ((ax + bx) // 2 + dx, (ay + by) // 2 + dy)]
            corner = following
            if corner == start:
                break
        if len(points) != 2 * len(after):
            raise _Retry  # a country with a hole in it
        return (*points, points[0])


def _names(rng: random.Random, count: int) -> list[str]:
    names: list[str] = []
    starts = STARTS.split()
    while len(names) < count:
        name = rng.choice(starts) + rng.choice(MIDDLES) + rng.choice(ENDS)
        if name not in names and not any(name[:4] == other[:4] for other in names):
            names.append(name)
    return names


def _profiles(grid: _Grid, parts: list[set[int]], land: set[int], height: list[float]) -> list[str]:
    """A third each: the longest coasts, then the highest ground, then plains."""
    count = len(parts)
    coast = [sum(n not in land for cell in p for n in grid.near[cell]) for p in parts]
    high = [sum(height[cell] for cell in p) / len(p) for p in parts]
    by_coast = sorted(range(count), key=lambda i: (-coast[i], i))[: count // 3]
    others = sorted(set(range(count)) - set(by_coast), key=lambda i: (-high[i], i))[: count // 3]
    return ["coast" if i in by_coast else "mountain" if i in others else "plains" for i in range(count)]


def _deal(rng, profiles: list[str], kinds: list[str], each: int) -> list[tuple[str, ...]]:
    """Deal deposit types so that every combination is equally common, within each profile too."""
    hands = list(combinations(kinds, each))
    dealt: list[tuple[str, ...]] = [()] * len(profiles)
    turn = rng.randrange(len(hands))
    for profile in PROFILES:
        members = [i for i, p in enumerate(profiles) if p == profile]
        rng.shuffle(members)
        for i in members:
            dealt[i] = hands[turn % len(hands)]
            turn += 1
    return dealt


def _paint(rng, grid: _Grid, parts, land, height, profiles, deposits) -> tuple[str, tuple[int, ...]]:
    """Terrain that agrees with what each country really has."""
    wet = _noise(rng, grid.columns, grid.rows, 10)
    inland = grid.steps_from([c for c in grid.near if c not in land])
    offshore = grid.steps_from(sorted(land))
    terrain, elevation = [], [0] * len(grid.near)
    owner = {cell: i for i, p in enumerate(parts) for cell in p}
    lift = {"mountain": 0.10, "plains": -0.12, "coast": -0.05}
    ridges = _noise(rng, grid.columns, grid.rows, 6)
    for cell in grid.near:
        if cell not in land:
            terrain.append(SHALLOWS if offshore[cell] <= 2 else SEA)
            continue
        i = owner[cell]
        up = 0.6 * height[cell] + 0.4 * ridges[cell] + lift[profiles[i]] - 0.15 / inland[cell]
        elevation[cell] = min(99, max(1, round(100 * up)))
        latitude = abs(2 * (cell // grid.columns) / (grid.rows - 1) - 1)
        trees = wet[cell] + (0.13 if "forest" in deposits[i] else -0.25)
        if latitude + 0.5 * (ridges[cell] - 0.5) + 0.4 * max(0.0, up - 0.5) > 0.88:
            terrain.append(SNOW)
        elif up > 0.57:
            terrain.append(MOUNTAIN)
        elif up > 0.49:
            terrain.append(HILLS)
        elif trees > 0.58:
            terrain.append(FOREST)
        elif latitude < 0.42 and wet[cell] < 0.42:
            terrain.append(DESERT)
        else:
            terrain.append(GRASS)
    return "".join(terrain), tuple(elevation)


def _layout(rng: random.Random, slots: int, kinds: list[str], deposit_types: int) -> PlanetMap:
    rows = 2
    while rows * (rows * 7 // 4) < slots * CELLS * 5 // 2 + 200:
        rows += 2
    grid = _Grid(rows * 7 // 4, rows)
    parts = []
    sizes = _continent_sizes(rng, slots)
    for land, count in zip(_grow_continents(rng, grid, sizes), sizes, strict=True):
        parts += _divide(rng, grid, land, count)
    parts.sort(key=lambda p: (sum(grid.middle(c)[0] for c in p) / len(p), min(p)))  # west to east
    land = set().union(*parts)
    height = _noise(rng, grid.columns, grid.rows, 12)
    profiles = _profiles(grid, parts, land, height)
    deposits = _deal(rng, profiles, kinds, deposit_types)
    terrain, elevation = _paint(rng, grid, parts, land, height, profiles, deposits)
    outline = _Outline(rng, grid)
    owner = {cell: i for i, p in enumerate(parts) for cell in p}
    names = _names(rng, slots)
    sites = []
    for i, part in enumerate(parts):
        depth = grid.steps_from([c for c in sorted(part) if any(n not in part for n in grid.near[c])], part)
        x, y = (sum(grid.middle(c)[k] for c in part) / len(part) for k in (0, 1))

        def off_center(cell, x=x, y=y):
            cx, cy = grid.middle(cell)
            return (cx - x) ** 2 + (cy - y) ** 2

        center = max(sorted(part), key=lambda c: (depth[c], -off_center(c)))
        away = grid.steps_from([center], part)
        spots = [c for c in sorted(part) if depth[c] >= 1 and away[c] >= 2] or sorted(part)
        rng.shuffle(spots)
        places: dict[str, int] = {}
        for kind in deposits[i]:  # spread out, and on fitting ground where there is any
            good = FITTING.get(kind, "")
            used = [center, *places.values()]

            def worth(cell, used=used, good=good):
                (cx, cy) = grid.middle(cell)
                gap = min(abs(cx - grid.middle(u)[0]) + abs(cy - grid.middle(u)[1]) for u in used)
                return min(gap, 150) + 60 * (terrain[cell] in good)

            places[kind] = max(spots, key=worth)
        near = {owner[n] for c in part for n in grid.near[c] if n in owner} - {i}
        sites.append(
            Site(
                slot=i,
                name=names[i],
                profile=profiles[i],
                position=i * 19 // slots,
                quality=location(rng, profiles[i]),
                deposits=deposits[i],
                neighbors=tuple(sorted(near)),
                coastal=any(n not in land for c in part for n in grid.near[c]),
                border=outline.ring(part),
                center=grid.middle(center),
                deposit_places={k: grid.middle(c) for k, c in places.items()},
            )
        )
    mean = sum(s.area for s in sites) / slots
    if any(abs(s.area - mean) > AREA_TOLERANCE * mean for s in sites):
        raise _Retry
    width, bottom = HALF_WIDTH * (2 * grid.columns + 1), QUARTER * (3 * grid.rows + 1)
    return PlanetMap(width, bottom, grid.columns, grid.rows, terrain, elevation, tuple(sites))


def generate_map(seed: int, slots: int, kinds: list[str], deposit_types: int) -> PlanetMap:
    for attempt in range(100):
        try:
            return _layout(random.Random(f"map:{seed}:{attempt}"), slots, sorted(kinds), deposit_types)
        except _Retry:
            continue
    raise RuleError("INVALID_REQUEST", f"no map found for seed {seed} with {slots} countries")
