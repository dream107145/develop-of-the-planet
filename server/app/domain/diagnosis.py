"""Why buildings stand still or run slowly, and how long stocks last. Changes nothing."""

import copy
from types import SimpleNamespace

from .economy import FULL, begin_hour, capacity, full_posts, storage_capacity, stored
from .ledger import Ledger
from .rules import DAY, HOUR, LOT, PPM

STILL = 10_000  # below 1% a building counts as standing still


def _next_hour(w, c):
    """What the engine would decide for the coming hour, worked out on copies."""
    trial, ledger = copy.deepcopy(c), Ledger()
    ledger.balances = dict(w.ledger.balances)
    world = SimpleNamespace(rules=w.rules, catalog=w.catalog, ledger=ledger, goods=w.goods)
    begin_hour(world, trial)
    return trial.hour


def buildings(w, c) -> dict[str, dict]:
    """For every building type: how much of it runs in the coming hour (ppm) and what holds it back."""
    hour, out = _next_hour(w, c), {}
    firm, gov = c.acct("firm"), c.acct("gov")
    space = storage_capacity(w, c) - stored(w, c)
    runs = {}
    for bid in hour["staffed"]:
        if bid == "admin" or not c.count(bid):
            continue
        b, limits = w.catalog.buildings[bid], []
        target = c.target.get(bid, PPM)
        run = hour["scale"].get(bid, 0) * PPM // max(1, _nominal(w, c, bid))
        staffed = hour["staffed"][bid]
        wear = c.condition.get(bid, PPM)
        if target < PPM:
            limits.append({"why": "staffing", "share": target})
        reached = staffed * PPM // max(1, wear) * PPM // max(1, c.productivity)
        if reached < target - STILL:
            cost = full_posts(w, c, bid) * target // PPM * w.rules.wage // 24
            poor = w.ledger[c.acct(b.owner)] < cost
            limits.append({"why": "money" if poor else "workers", "share": reached})
        if wear < 950_000:
            limits.append({"why": "condition", "share": wear})
        if c.productivity < PPM:
            limits.append({"why": "shortages", "share": c.productivity})
        for flow in ("power", "water"):
            if flow in b.inputs and hour["cover"][flow] < PPM:
                limits.append({"why": "input", "resource": flow, "share": hour["cover"][flow]})
        runs[bid] = run
        out[bid] = {"run": run, "limits": limits}
    made = {}
    for bid, run in runs.items():
        for res, rate in w.catalog.buildings[bid].outputs.items():
            made[res] = made.get(res, 0) + rate * hour["scale"][bid] // FULL * HOUR // DAY if run else 0
    for bid, state in out.items():
        b = w.catalog.buildings[bid]
        for res, rate in b.inputs.items():
            if not w.catalog.resources[res].storable or bid == "transport_terminal":
                continue
            need = rate * hour["scale"].get(bid, 0) // FULL * HOUR // DAY
            have = w.goods.have(firm, res) + (w.goods.have(gov, res) if b.owner == "gov" else 0)
            have += made.get(res, 0)
            if have < max(1, need):
                _limit(state, "input", res, have * PPM // max(1, need))
        for dep, rate in b.deposits.items():
            need = rate * hour["scale"].get(bid, 0) // FULL * HOUR // DAY
            if c.deposits.get(dep, 0) < max(1, need):
                _limit(state, "deposit", dep, 0)
        if any(w.catalog.resources[r].storable for r in b.outputs) and space <= 0:
            _limit(state, "storage", None, 0)
    return out


def _limit(state: dict, why: str, resource: str | None, share: int) -> None:
    share = min(PPM, share)
    entry = {"why": why, "share": share}
    if resource:
        entry["resource"] = resource
    state["limits"].append(entry)
    state["run"] = state["run"] * share // PPM


def _nominal(w, c, bid: str) -> int:
    """The scale of a fully staffed, well kept building type on this land."""
    return capacity(w, c, bid) * c.quality.get(bid, 1000) * PPM


def daily_flows(w, c, state: dict[str, dict] | None = None) -> dict[str, dict]:
    """Per stored good: made and needed per day at the present rate, and the days the stock lasts."""
    state = state or buildings(w, c)
    made: dict[str, int] = {}
    used: dict[str, int] = {"food": c.population * LOT // 1000}
    for bid, s in state.items():
        b = w.catalog.buildings[bid]
        full = _nominal(w, c, bid)
        # What a building would take if nothing but its missing inputs held it back.
        wanted = PPM
        for limit in s["limits"]:
            if limit["why"] != "input" or not w.catalog.resources[limit["resource"]].storable:
                wanted = min(wanted, limit["share"])
        for res, rate in b.inputs.items():
            if w.catalog.resources[res].storable and bid != "transport_terminal":
                used[res] = used.get(res, 0) + rate * full // FULL * wanted // PPM
        for res, rate in b.outputs.items():
            if w.catalog.resources[res].storable:
                made[res] = made.get(res, 0) + rate * full // FULL * s["run"] // PPM
    out = {}
    for res in w.catalog.resources.values():
        if not res.storable:
            continue
        have = w.goods.have(c.acct("firm"), res.id) + w.goods.have(c.acct("gov"), res.id)
        plus, minus = made.get(res.id, 0), used.get(res.id, 0)
        days = None if minus <= plus else have * 100 // (minus - plus)  # hundredths
        out[res.id] = {"have": have, "made": plus, "used": minus, "days_left": days}
    return out
