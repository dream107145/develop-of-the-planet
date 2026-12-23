"""Which building stands on which plot, and where a country's plots lie on the map.

A country has numbered plots; plot 0 is nearest the capital. `Country.plots` maps a plot to
[type, level, project]. The level is -1 while a new building goes up, and project is 0 when nothing is being
built there. The place has no economic effect (decision S2 of the Stage 2 plan).
"""

from bisect import bisect
from functools import lru_cache
from itertools import pairwise
from math import hypot, sqrt

from .errors import RuleError

# The starting country, from the capital outwards.
OUTWARDS = "housing_district clinic education_center warehouse transport_terminal".split()
OUTWARDS += ["water_plant", "renewable_power"]
FLATTEN = 0.62  # rows are closer together than columns, because the map is seen from an angle
MARGIN = 34  # map units between a plot and the border
SIGN = 50  # and between a plot and a deposit sign


def first_free(w, c) -> int:
    return next((n for n in range(w.rules.plots) if str(n) not in c.plots), -1)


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
        if not 0 <= plot < w.rules.plots:
            raise RuleError("OVER_CAP", "all plots are in use" if plot < 0 else "there is no such plot")
        return plot
    fits = [n for n in range(w.rules.plots) if c.plots.get(str(n)) == [bid, level, 0]]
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
        if not 0 <= int(key) < w.rules.plots:
            raise RuleError("PLOT_MISMATCH", f"{c.id} plot {key}")
        if level >= 0:
            counts.setdefault(bid, [0, 0, 0])[level] += 1
        if project:
            work[project] = (bid, level)
    if counts != {b: list(n) for b, n in c.bld.items() if any(n)}:
        raise RuleError("PLOT_MISMATCH", f"{c.id} buildings")
    if work != {p.id: (p.type, p.from_level) for p in c.projects}:
        raise RuleError("PLOT_MISMATCH", f"{c.id} projects")


@lru_cache(maxsize=512)
def places(border: tuple, center: tuple, signs: tuple, count: int) -> tuple[tuple[int, int], ...]:
    """Evenly spaced spots inside a border (a closed ring), nearest the capital first."""
    edges = list(pairwise(border))
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in edges)) / 2
    xs, ys = [p[0] for p in border], [p[1] for p in border]
    wide = 0.9 * sqrt(area / (FLATTEN * count))  # borders never leave room for more
    while wide > 8:
        spots, high, row = [], wide * FLATTEN, 0
        y = min(ys)
        while y < max(ys):
            near = [e for e in edges if min(e[0][1], e[1][1]) - MARGIN < y < max(e[0][1], e[1][1]) + MARGIN]
            walls = sorted(
                (bx - ax) * (y - ay) / (by - ay) + ax for (ax, ay), (bx, by) in near if (ay > y) != (by > y)
            )
            x = min(xs) + (row % 2) * wide / 2
            while x < max(xs):
                if bisect(walls, x) % 2 and _fits(x, y, near, signs):
                    spots.append((round(x), round(y)))
                x += wide
            y, row = y + high, row + 1
        if len(spots) >= count:
            spots.sort(key=lambda s: (hypot(s[0] - center[0], (s[1] - center[1]) / FLATTEN), s))
            return tuple(spots[:count])
        wide *= 0.98
    raise RuleError("CONFLICT", "this land has no room for its plots")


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
