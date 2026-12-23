"""Paired test of fixes for the first six weeks: medicine shortages and company losses.

python -m simulation_lab.early_game [--seeds 12] [--workers 20]

Rule variants exist only in this file. The approved rules and catalog are not changed.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from statistics import median

from app.content import load_catalog
from app.domain.rules import DAY, LOT, Rules

from . import planet
from .experiments import OUT, plan, share, summary

CAREFUL = {"paces_care": True, "watches_inputs": True}


def medicine(lots):
    return {"starter_goods": Rules().starter_goods | {"medicine": lots * LOT}}


def demand(*factors):
    return {"stage_demand": factors}


def early(*types):
    return {t: {"stage": 1} for t in types}


INPUT_AWARE = {"watches_inputs": True}
MORE_TIMBER = {"timber_mill": {"outputs": {"timber": 150 * LOT}, "deposits": {"forest": 150 * LOT}}}
VARIANTS = {  # name: rules, building changes, player habits
    "approved rules": ({}, {}, {}),
    "medicine 150": (medicine(150), {}, {}),
    "medicine 300": (medicine(300), {}, {}),
    "early lab": ({}, early("medicine_lab"), {}),
    "demand x2 x4": (demand(1, 2, 4, 8, 10, 10), {}, {}),
    "timber +50%": ({}, MORE_TIMBER, {}),
    "players pace clinics": ({}, {}, {"paces_care": True}),
    "players watch inputs": ({}, {}, INPUT_AWARE),
    "players do both": ({}, {}, CAREFUL),
    "watch inputs + medicine 150": (medicine(150), {}, INPUT_AWARE),
    "watch inputs + medicine 300": (medicine(300), {}, INPUT_AWARE),
    "watch inputs + early lab": ({}, early("medicine_lab"), INPUT_AWARE),
    "do both + medicine 150": (medicine(150), {}, CAREFUL),
}


def run(name, seed):
    rules, changes, habits = VARIANTS[name]
    base = load_catalog()
    buildings = base.buildings | {b: replace(base.buildings[b], **x) for b, x in changes.items()}
    planet.load_catalog = lambda: replace(base, buildings=buildings)
    p = planet.Planet(seed, plan(48, seed), rules=Rules(**rules))
    for a in p.agents.values():
        for key, value in habits.items():
            setattr(a, key, value)
    out, done = {}, 0
    for day in (30, 90):
        p.run(day - done)
        done = day
        out[day] = [summary(p, cid) for cid in p.agents]
    reach = p.w.catalog.building("clinic").capacity["health_coverage"]
    out["days"] = [
        (sum(d["health"] for d in t), reach * sum(d["clinics"] for d in t), median(d["profit"] for d in t))
        for t in zip(*(c.history for c in p.w.countries.values()), strict=True)
    ]
    out["lots"] = sum(q for minute, _, _, q in p.w.trades if minute >= 83 * DAY) // LOT
    return out


def analyse(runs) -> dict:
    rows = {d: [x for r in runs for x in r[d]] for d in (30, 90)}

    def supply(a, b):
        days = [d for r in runs for d in r["days"][a - 1 : b]]
        return round(100 * sum(d[0] for d in days) / sum(d[1] for d in days), 1)

    def viable(day):
        styles = {x["strategy"] for x in rows[day]}
        return sum(median(x["profit7"] for x in rows[day] if x["strategy"] == s) > 0 for s in styles)

    def gap(day):
        sites = {x["site"] for x in rows[day]}
        mids = [median(x["ndi"] for x in rows[day] if x["site"] == s) for s in sites]
        return round(100 * (max(mids) - min(mids)) / max(mids), 1)

    def mid(day, key, scale):
        return round(median(x[key] for x in rows[day]) / scale, 2)

    profit = [median(r["days"][n][2] for r in runs) / 100 for n in range(90)]
    return {
        "supply_1_30": supply(1, 30),
        "supply_31_90": supply(31, 90),
        "worst_supply": min(supply(n, n) for n in range(1, 91)),
        "viable30": viable(30),
        "viable90": viable(90),
        "loss_days": sum(x < 0 for x in profit),
        "worst_profit_c": round(min(profit[1:])),
        "solvent90": share(rows[90], "solvent"),
        "covered90": share(rows[90], "covered"),
        "score30": mid(30, "ndi", 1),
        "score90": mid(90, "ndi", 1),
        "gdp90": mid(90, "gdp", 10**8),
        "health90": mid(90, "health", 10_000),
        "site_gap30": gap(30),
        "lots_week90": round(sum(r["lots"] for r in runs) / len(rows[90])),
    }


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--seeds", type=int, default=12)
    args.add_argument("--workers", type=int, default=20)
    opt = args.parse_args()
    with ProcessPoolExecutor(opt.workers) as pool:
        jobs = {name: [pool.submit(run, name, s) for s in range(opt.seeds)] for name in VARIANTS}
        results = {name: analyse([f.result() for f in runs]) for name, runs in jobs.items()}
    data = {"rules": Rules().version, "seeds": opt.seeds, "variants": results}
    (OUT / "early_game.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name, r in results.items():
        print(f"{name:38}", *r.values())
    print(*r)


if __name__ == "__main__":
    main()
