"""Paired test of the Stage 0 report proposals P1-P4 against the approved rules.

python -m simulation_lab.proposals [--seeds 12] [--workers 16] [--only "P4 double reach"]
"""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from statistics import median

from app.domain.rules import DAY, LOT, PPM, Rules

from .experiments import OUT, plan, share, summary
from .planet import Planet

DEPOSITS = ("forest", "fuel", "iron", "stone")


def deal(count):
    """P2: give each location `count` deposit types, dealt evenly and independently of strategy."""
    hands = list(combinations(DEPOSITS, count))
    return lambda seed, slot: hands[(slot + slot // len(hands) + seed) % len(hands)]


def starter_medicine(lots):
    return {"starter_goods": Rules().starter_goods | {"medicine": lots * LOT}}


def demand(*factors):
    return {"stage_demand": tuple(PPM * f // 2 for f in factors)}


REACH = {"care_reach": 2}
VARIANTS = {  # rules, deposit types per location, whether players adapt a failing plan
    "approved rules": ({}, 4, True),
    "P1 reserve 30 lots": ({"reserve_medicine_share": 500_000}, 4, True),
    "P1b starter 120 lots": (starter_medicine(120), 4, True),
    "P2 two deposits": ({}, 2, True),
    "P2 two deposits, fixed plans": ({}, 2, False),
    "P2b three deposits": ({}, 3, True),
    "P3 demand x1 to x4": (demand(2, 3, 4, 5, 6, 8), 4, True),
    "P3b demand x1 to x10": (demand(2, 6, 12, 16, 20, 20), 4, True),
    "P4 double reach": (REACH, 4, True),
    "P2 + P4": (REACH, 2, True),
    "P2b + P3b + P4": (REACH | demand(2, 6, 12, 16, 20, 20), 3, True),
}


def run(name, seed):
    rules, count, adapts = VARIANTS[name]
    reach = rules.get("care_reach", 1)
    p = Planet(seed, plan(48, seed), rules=Rules(**rules), deposits=deal(count))
    for a in p.agents.values():
        a.care_cap, a.adapts = 6 if reach == 1 else 5, adapts
    out, done = {}, 0
    for day in (7, 30, 90):
        p.run(day - done)
        done = day
        rows = [summary(p, cid) for cid in p.agents]
        for cid, row in zip(p.agents, rows, strict=True):
            row["site"] = "+".join(sorted(p.w.countries[cid].deposits))
            row["clinic_use"] /= reach
            row["partners"] = len(p.w.countries[cid].partners)
        lots = Counter()
        for minute, res, _, qty in p.w.trades:
            if minute >= (day - 7) * DAY:
                lots[res] += qty // LOT
        out[day] = {"rows": rows, "orders": dict(p.w.stats), "lots": dict(lots)}
    return out


def spread(rows, key) -> float:
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r["ndi"])
    mids = [median(v) for v in groups.values()]
    return round(100 * (max(mids) - min(mids)) / max(mids), 1)


def fill(runs, start, end):
    def total(kind, day):
        return sum(r[day]["orders"].get(f"{kind}:medicine", 0) for r in runs) if day else 0

    wanted = total("wanted", end) - total("wanted", start)
    return round(100 * (total("arrived", end) - total("arrived", start)) / wanted, 1) if wanted else None


def analyse(runs) -> dict:
    rows = {d: [x for r in runs for x in r[d]["rows"]] for d in (7, 30, 90)}

    def mid(day, key, scale=1, digits=1):
        return round(median(x[key] for x in rows[day]) / scale, digits)

    lots = {d: Counter() for d in rows}
    for r in runs:
        for d in rows:
            lots[d].update(r[d]["lots"])
    styles = defaultdict(list)
    for x in rows[90]:
        styles[x["strategy"]].append(x["profit7"])
    return {
        "starts_ok": share(rows[7], "start_ok"),
        "covered90": share(rows[90], "covered"),
        "solvent90": share(rows[90], "solvent"),
        "stage3_day90": round(100 * sum(x["stage"] >= 3 for x in rows[90]) / len(rows[90]), 1),
        "viable_styles": sum(median(v) > 0 for v in styles.values()),
        "medicine_fill": {"to7": fill(runs, 0, 7), "to30": fill(runs, 7, 30), "to90": fill(runs, 30, 90)},
        "medicine_fill_all": fill(runs, 0, 90),
        "clinic_need_day7": round(100 * sum(x["clinic_use"] for x in rows[7]) / len(rows[7]), 1),
        "lots_per_country_week": {d: round(sum(v.values()) / len(rows[d]), 1) for d, v in lots.items()},
        "goods_day90": {k: round(v / len(rows[90]), 1) for k, v in lots[90].most_common(6)},
        "partners90": mid(90, "partners"),
        "gdp": {d: mid(d, "gdp", 10**8, 2) for d in rows},
        "score": {d: mid(d, "ndi") for d in rows},
        "site_gap": {d: spread(rows[d], "site") for d in (30, 90)},
        "place_gap": {d: spread(rows[d], "place") for d in (30, 90)},
        "health90": mid(90, "health", 10_000),
        "welfare90": mid(90, "welfare", 10_000),
        "tax90": mid(90, "tax", 10_000),
        "treasury_day_k": mid(90, "gov7", 10**5),
        "home_m": mid(90, "home", 10**8),
        "firm_m": mid(90, "firm", 10**8),
    }


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--seeds", type=int, default=12)
    args.add_argument("--workers", type=int, default=16)
    args.add_argument("--only", help="run one variant and merge it into the existing report")
    opt = args.parse_args()
    names = [opt.only] if opt.only else list(VARIANTS)
    with ProcessPoolExecutor(opt.workers) as pool:
        jobs = {v: [pool.submit(run, v, s) for s in range(opt.seeds)] for v in names}
        result = {v: analyse([f.result() for f in futures]) for v, futures in jobs.items()}
    OUT.mkdir(exist_ok=True)
    report, merged = OUT / "proposals.json", result
    if opt.only:
        old = json.loads(report.read_text(encoding="utf-8"))
        if old["seeds"] != opt.seeds:
            raise SystemExit("--only needs the same number of seeds as the existing report")
        merged = old["variants"] | json.loads(json.dumps(result))
    text = json.dumps({"seeds": opt.seeds, "variants": merged}, indent=1)
    report.write_text(text + "\n", encoding="utf-8", newline="\n")
    for name, r in result.items():
        print(name, json.dumps(r))


if __name__ == "__main__":
    main()
