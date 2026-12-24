"""Which building stands on which plot, and where a country's plots lie on the map.

A country has numbered plots; plot 0 is nearest the capital. `Country.plots` maps a plot to
[type, level, project]. The level is -1 while a new building goes up, and project is 0 when nothing is being
built there. The place has no economic effect (decision S2 of the Stage 2 plan).
Plots of a new town have numbers from 1000 times the number of the town.
"""

from bisect import bisect
from functools import lru_cache
from itertools import pairwise
from math import hypot

from .errors import RuleError

# The starting country, from the capital outwards.
OUTWARDS = "housing_district clinic education_center warehouse transport_terminal".split()
OUTWARDS += ["water_plant", "renewable_power"]
FLATTEN = 0.56  # depth looks shorter, because the map is seen from an angle
PLOT = 57  # map units along one plot; the client's view/town.gd uses the same numbers
BLOCK = 2 * PLOT + 16  # two plots and a street
MARGIN = 34  # map units between a plot and the border
SIGN = 50  # and between a plot and a deposit sign
TOWN_PLOTS = 100  # places in a new town
TOWN_SPARE = 130  # the client leaves out those that its rivers and lakes cover
TOWN_ROOM = 40  # a town needs at least this many places
TOWN_BLOCKS = 4  # blocks from the square of a new town to its edge
TOWN_FROM_CAPITAL = 700  # map units between their middles; up and down, land looks shorter
TOWN_FROM_TOWN = 650


def first_free(w, c) -> int:
    return next((n for n in range(w.rules.plots) if str(n) not in c.plots), -1)


def exists(w, c, plot: int) -> bool:
    if plot < 1000:
        return 0 <= plot < w.rules.plots
    ready = any(t["id"] == plot // 1000 and not t["project"] for t in c.towns)
    return ready and plot % 1000 < TOWN_PLOTS


def fill(w, c) -> None:
    """Give every building a plot. Used at activation, and for countries saved before plots existed."""
    order = [b for b in OUTWARDS if b in c.bld] + sorted(b for b in c.bld if b not in OUTWARDS)
    spots = [[bid, level, 0] for bid in order for level, n in enumerate(c.bld[bid]) for _ in range(n)]
    c.plots = {str(n): spot for n, spot in enumerate(spots)}
    for p in c.projects:
        reserve(w, c, p.type, p.from_level, None, p.id)


def find(w, c, bid: str, level: int, plot: int | None) -> int:
    """The plot a project will use: the chosen one, or the first that fits. Refuses one that does not fit."""
    if level < 0:
        if plot is None:
            plot = first_free(w, c)
        elif str(plot) in c.plots:
            raise RuleError("CONFLICT", "that plot is already in use")
        if not exists(w, c, plot):
            raise RuleError("OVER_CAP", "all plots are in use" if plot < 0 else "there is no such plot")
        return plot
    fits = sorted(int(n) for n, spot in c.plots.items() if spot == [bid, level, 0])
    if plot is None and fits:
        return fits[0]
    if plot not in fits:
        raise RuleError("CONFLICT", "no building of that level is free to upgrade there")
    return plot


def reserve(w, c, bid: str, level: int, plot: int | None, project: int) -> None:
    c.plots[str(find(w, c, bid, level, plot))] = [bid, level, project]


def finish(c, project, done: bool) -> None:
    """The building stands, or the work was cancelled."""
    plot = next(k for k, spot in c.plots.items() if spot[2] == project.id)
    if done:
        c.plots[plot] = [project.type, project.from_level + 1, 0]
    elif project.from_level < 0:
        del c.plots[plot]
    else:
        c.plots[plot] = [project.type, project.from_level, 0]


def audit(w, c) -> None:
    """Plots and the economy's building counts must tell the same story."""
    counts: dict[str, list[int]] = {}
    work = {}
    for key, (bid, level, project) in c.plots.items():
        if not exists(w, c, int(key)):
            raise RuleError("PLOT_MISMATCH", f"{c.id} plot {key}")
        if level >= 0:
            counts.setdefault(bid, [0, 0, 0])[level] += 1
        if project:
            work[project] = (bid, level)
    if counts != {b: list(n) for b, n in c.bld.items() if any(n)}:
        raise RuleError("PLOT_MISMATCH", f"{c.id} buildings")
    if work != {p.id: (p.type, p.from_level) for p in c.projects if p.type != "town"}:
        raise RuleError("PLOT_MISMATCH", f"{c.id} projects")
    if [t["project"] for t in c.towns if t["project"]] != [p.id for p in c.projects if p.type == "town"]:
        raise RuleError("PLOT_MISMATCH", f"{c.id} towns")


@lru_cache(maxsize=512)
def places(
    border: tuple, center: tuple, signs: tuple, count: int, size: int = 0
) -> tuple[tuple[int, int], ...]:
    """The town plan: plots in blocks of two by two with streets around them, nearest the capital first.

    Seen from an angle, streets run down to the right and down to the left. The block around the capital
    stays free for the town square. Only spots inside the border (a closed ring) count. With a size, in
    blocks, the town does not grow beyond it and may have fewer places.
    """
    edges = list(pairwise(border))
    reach = max(hypot(x - center[0], (y - center[1]) / FLATTEN) for x, y in border)
    rows: dict[float, tuple[list, list]] = {}
    fixed, size = size > 0, size or 8  # blocks from the capital to the edge of the town
    while True:
        spots = []
        for a, b in _blocks(size):
            for right, left in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                u, v = a * BLOCK + right * PLOT / 2, b * BLOCK + left * PLOT / 2
                x, y = center[0] + (u - v) / 2, center[1] + (u + v) / 2 * FLATTEN
                if y not in rows:
                    near = [
                        e
                        for e in edges
                        if min(e[0][1], e[1][1]) - MARGIN < y < max(e[0][1], e[1][1]) + MARGIN
                    ]
                    walls = sorted(
                        (bx - ax) * (y - ay) / (by - ay) + ax
                        for (ax, ay), (bx, by) in near
                        if (ay > y) != (by > y)
                    )
                    rows[y] = (near, walls)
                near, walls = rows[y]
                if bisect(walls, x) % 2 and _fits(x, y, near, signs):
                    spots.append((round(x), round(y)))
        if fixed or len(spots) >= count:
            return tuple(spots[:count])
        if size * BLOCK > 2 * reach:
            raise RuleError("CONFLICT", "this land has no room for its plots")
        size = size * 3 // 2


@lru_cache(maxsize=16)
def _blocks(size: int) -> list[tuple[int, int]]:
    """All blocks but the town square in a circle, nearest first."""
    span = range(-size, size + 1)
    inside = [(a, b) for a in span for b in span if 0 < a * a + b * b <= size * size]
    return sorted(inside, key=lambda s: (s[0] ** 2 + s[1] ** 2, s))


def _fits(x: float, y: float, near: list, signs: tuple) -> bool:
    """Far enough from the border and from deposit signs."""
    for (ax, ay), (bx, by) in near:
        if min(ax, bx) - x > MARGIN or x - max(ax, bx) > MARGIN:
            continue
        dx, dy = bx - ax, by - ay
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        if hypot(x - ax - t * dx, y - ay - t * dy) < MARGIN:
            return False
    return all(hypot(x - a, y - b) >= SIGN for a, b in signs)


def town_places(border: tuple, center: tuple, signs: tuple) -> tuple[tuple[int, int], ...]:
    return places(border, center, signs, TOWN_SPARE, TOWN_BLOCKS)


def _inside(border: tuple, x: float, y: float) -> bool:
    walls = 0
    for (ax, ay), (bx, by) in pairwise(border):
        walls += (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax
    return walls % 2 == 1


def check_ground(border: tuple, center: tuple, signs: tuple) -> None:
    """A new town needs room for its square and enough building places on the country's own land."""
    x, y = center
    if not _inside(border, x, y):
        raise RuleError("CONFLICT", "this land is not yours")
    wide, high = BLOCK / 2, BLOCK / 2 * FLATTEN  # from the middle of the square to its corners
    corners = [(x - wide, y), (x + wide, y), (x, y - high), (x, y + high)]
    if not all(_inside(border, *at) for at in corners) or any(
        hypot(x - a, (y - b) / FLATTEN) < 2 * SIGN for a, b in signs
    ):
        raise RuleError("CONFLICT", "there is no room for a town square here")
    if len(town_places(border, center, signs)) < TOWN_ROOM:
        raise RuleError("CONFLICT", "there is too little room for a town here")
