"""Building and upgrading: quote, reserve, hourly progress, cancel (doc 02 section 7, doc 18 section 5)."""

from . import layout, towns
from .errors import RuleError
from .rules import HOUR, LOT, PPM
from .state import Project


def quote(w, c, bid: str, from_level: int = -1) -> dict:
    """Total contract cost, duration and materials. from_level -1 is a new building."""
    r, b = w.rules, w.catalog.building(bid)
    level = from_level + 1
    stage = b.stage if level == 0 else min(6, max(2 + level, b.stage + level))
    cost_pct, time_pct = r.level_cost[level], r.level_time[level]
    cost = b.cost * cost_pct // 100
    if level == 0:
        extra = c.count(bid) - c.starter.get(bid, 0) + sum(p.type == bid for p in c.projects)
        crowd = min(r.crowding_max, max(0, extra - r.crowding_free) * r.crowding_step)
        cost += cost * crowd // PPM
    materials = {k: -(-q * cost_pct // 100) for k, q in b.materials.items()}
    value = sum(q * w.catalog.resources[k].price for k, q in materials.items()) // LOT
    return {
        "stage": stage,
        "cost": cost,
        "minutes": -(-b.hours * time_pct // 100) * HOUR,
        "materials": materials,
        "material_value": value,
        "payer": b.owner,
    }


def start(w, c, bid: str, from_level: int = -1, plot: int | None = None) -> int:
    from .economy import plots_used

    if from_level not in (-1, 0, 1):
        raise RuleError("RULE_FORBIDDEN", "maximum level is 3")
    q = quote(w, c, bid, from_level)
    if c.stage < q["stage"]:
        raise RuleError("RULE_FORBIDDEN", f"this needs civilization stage {q['stage']}")
    if from_level < 0:
        if plots_used(w, c) + w.catalog.building(bid).plots > w.rules.plots:
            raise RuleError("OVER_CAP", "all plots are in use")
    elif c.bld.get(bid, [0, 0, 0])[from_level] <= c.upgrading.get(bid, [0, 0, 0])[from_level]:
        raise RuleError("CONFLICT", "no building of that level is free to upgrade")
    if any(d not in c.deposits for d in w.catalog.building(bid).deposits):
        raise RuleError("RULE_FORBIDDEN", "this country does not have the deposit it needs")
    room_in_queue(w, c, q["minutes"])
    plot = layout.find(w, c, bid, from_level, plot)
    project = pay(w, c, bid, from_level, q)
    layout.reserve(w, c, bid, from_level, plot, project.id)
    if from_level >= 0:
        c.upgrading.setdefault(bid, [0, 0, 0])[from_level] += 1
    return project.id


def room_in_queue(w, c, minutes: int) -> None:
    if sum(p.minutes - p.done for p in c.projects) + minutes > w.rules.queue_minutes:
        raise RuleError("OVER_CAP", "the building queue holds at most 48 hours of work")


def pay(w, c, bid: str, from_level: int, q: dict) -> Project:
    """Set aside the money and materials of a quote and put the project in the queue."""
    firm = c.acct("firm")
    for res, qty in q["materials"].items():
        if w.goods.have(firm, res) < qty:
            raise RuleError("INSUFFICIENT_STOCK", res)
    w.ledger.move("project escrow", c.acct(q["payer"]), c.acct("projects"), q["cost"])
    for res, qty in q["materials"].items():
        w.goods.reserve(firm, res, qty)
    project = Project(
        w.next_id(), bid, from_level, q["payer"], q["cost"], q["minutes"], q["materials"], q["material_value"]
    )
    c.projects.append(project)
    return project


def progress_projects(w, c, crews: int) -> None:
    """One hour of work for each staffed project. Money and materials are used in step with progress."""
    from .economy import pay_households

    firm, escrow = c.acct("firm"), c.acct("projects")
    for p in list(c.projects[:crews]):
        p.done += HOUR
        for res, qty in p.materials.items():
            used = qty * p.done // p.minutes
            w.goods.remove(firm, res, used - p.used.get(res, 0), "built", reserved=True)
            p.used[res] = used
        labor = (p.cost - p.material_value) * w.rules.contractor_share // PPM
        home = labor * p.done // p.minutes
        supplier = (p.cost - labor) * p.done // p.minutes
        pay_households(w, c, escrow, home - p.paid_home)
        c.tally("build_labor", home - p.paid_home)
        # A firm supplying its own project is paying itself, so only public projects add firm revenue.
        w.ledger.move("project materials", escrow, firm, supplier - p.paid_firm)
        if p.payer == "gov":
            c.tally("firm_revenue", supplier - p.paid_firm)
        p.paid_home, p.paid_firm = home, supplier
        if p.done >= p.minutes:
            c.projects.remove(p)
            if p.type == towns.TYPE:
                towns.finish(w, c, p, done=True)
                continue
            layout.finish(c, p, done=True)
            levels = c.bld.setdefault(p.type, [0, 0, 0])
            if p.from_level >= 0:
                levels[p.from_level] -= 1
                c.upgrading[p.type][p.from_level] -= 1
                c.upgrades += 1
            else:
                c.completed += 1
            levels[p.from_level + 1] += 1
            c.note(w.minute, "built", type=p.type, level=p.from_level + 2)


def cancel(w, c, project_id: int) -> None:
    """Return unspent escrow and unused materials only."""
    p = next((p for p in c.projects if p.id == project_id), None)
    if p is None:
        raise RuleError("CONFLICT", "that project is already finished or cancelled")
    w.ledger.move("project refund", c.acct("projects"), c.acct(p.payer), p.cost - p.paid_home - p.paid_firm)
    for res, qty in p.materials.items():
        w.goods.release(c.acct("firm"), res, qty - p.used.get(res, 0))
    if p.from_level >= 0:
        c.upgrading[p.type][p.from_level] -= 1
    if p.type == towns.TYPE:
        towns.finish(w, c, p, done=False)
    else:
        layout.finish(c, p, done=False)
    c.projects.remove(p)
