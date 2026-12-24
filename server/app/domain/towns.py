"""New towns away from the capital (V3-027). A town costs the treasury money, and materials and time.

It brings building places of its own; the limit on buildings in the whole country stays the same. Where a
building stands has no economic effect.
"""

import random
from math import hypot

from . import layout
from .errors import RuleError
from .geography import ENDS, MIDDLES, STARTS
from .rules import HOUR, LOT
from .state import Project

TYPE = "town"  # the type of its project


def quote(w, c) -> dict:
    r = w.rules
    value = sum(q * w.catalog.resources[k].price for k, q in r.town_materials.items()) // LOT
    cost = r.town_cost + len(c.towns) * r.town_cost_step
    return {
        "stage": 1,
        "cost": cost,
        "minutes": r.town_hours * HOUR,
        "materials": dict(r.town_materials),
        "material_value": value,
        "payer": "gov",
    }


def _apart(x: float, y: float) -> float:
    return hypot(x, y / layout.FLATTEN)


def check(w, c, x: int, y: int, center: tuple[int, int]) -> None:
    if len(c.towns) >= w.rules.towns:
        raise RuleError("OVER_CAP", f"a country can have {w.rules.towns} new towns")
    if _apart(x - center[0], y - center[1]) < layout.TOWN_FROM_CAPITAL:
        raise RuleError("CONFLICT", "this is too close to the capital")
    if any(_apart(x - t["x"], y - t["y"]) < layout.TOWN_FROM_TOWN for t in c.towns):
        raise RuleError("CONFLICT", "this is too close to another town")


def found(w, c, x: int, y: int, center: list[int]) -> int:
    """Start a new town. The caller has made sure that the land there belongs to the country."""
    from . import construction

    check(w, c, x, y, tuple(center))
    q = quote(w, c)
    construction.room_in_queue(w, c, q["minutes"])
    project = construction.pay(w, c, TYPE, -1, q)
    number = next(n for n in range(1, w.rules.towns + 1) if all(t["id"] != n for t in c.towns))
    dice = random.Random(f"{c.id} {x} {y}")
    name = dice.choice(STARTS.split()) + dice.choice(MIDDLES) + dice.choice(ENDS)
    c.towns.append({"id": number, "name": name, "x": x, "y": y, "project": project.id})
    return project.id


def finish(w, c, project: Project, done: bool) -> None:
    town = next(t for t in c.towns if t["project"] == project.id)
    if done:
        town["project"] = 0
        c.note(w.minute, "town", name=town["name"])
    else:
        c.towns.remove(town)
