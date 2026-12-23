"""Stage 0 balance experiments (docs 09 and 17).

    python -m simulation_lab.experiments [--seeds 30] [--workers 16]

Writes simulation_lab/reports/stage3.json. Same seeds and rules always give the same results.
"""

import argparse
import json
import random
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median

from app.domain import agents, layout
from app.domain.agents import STRATEGIES
from app.domain.diagnosis import STILL, buildings
from app.domain.geography import PROFILES, location
from app.domain.rules import DAY, LOT, PPM, Rules

from .metrics import ndi
from .planet import Planet

NEEDS = ("food", "water", "power", "shelter")
OUT = Path(__file__).parent / "reports"
STYLES, PLACES = list(STRATEGIES), list(PROFILES)


def plan(n, seed, activity=lambda i: 1.0):
    """Rotate strategies and places so every pairing appears across seeds."""
    return [(STYLES[(i + seed) % 5], PLACES[(i // 5 + i + seed) % 3], activity(i)) for i in range(n)]


def covered(days, floor=900_000) -> bool:
    return all(d[k] >= floor for d in days for k in NEEDS)


def solvent(days) -> bool:
    """No default, and both the treasury and firms can always meet the next day's costs."""
    return all(d["defaults"] == 0 and d["gov"] >= d["gov_cost"] and d["firm"] >= d["firm_cost"] for d in days)


def runway_ok(day) -> bool:
    """Doc 02 section 11: cash divided by daily net burn, with a warning below three days."""
    firm_burn, gov_burn = -day["profit"], day["gov_cost"] - day["receipts"]
    return day["firm"] >= 3 * firm_burn and day["gov"] >= 3 * gov_burn


def summary(p, cid):
    w, c, a = p.w, p.w.countries[cid], p.agents[cid]
    h = c.history
    week = h[-7:]
    reach = w.catalog.building("clinic").capacity["health_coverage"]
    last = h[-1]
    return {
        "strategy": a.strategy,
        "place": p.profile[cid],
        "site": "+".join(sorted(c.deposits)),
        "activity": a.activity,
        "ndi": round(ndi(w, c), 2),
        "start_ok": covered(h[:3]),
        "covered": covered(h),
        "solvent": solvent(h),
        "profit7": median(d["profit"] for d in week),
        "gov7": (week[-1]["gov"] - week[0]["gov"]) / max(1, len(week) - 1),
        "home7": (week[-1]["home"] - week[0]["home"]) / max(1, len(week) - 1),
        "clinic_use": sum(d["health"] for d in week) / (reach * sum(d["clinics"] for d in week)),
        "tax": last["tax"],
        "gdp": last["gdp"],
        "welfare": last["welfare"],
        "health": last["health"],
        "stage": last["stage"],
        "gov": last["gov"],
        "firm": last["firm"],
        "home": last["home"],
    }


def main_run(seed, share=PPM, activity=None, careless=False):
    acts = (lambda i: activity[(i + seed) % len(activity)]) if activity else (lambda i: 1.0)
    p = Planet(seed, plan(48, seed, acts), rules=Rules(contractor_share=share))
    for a in p.agents.values():
        a.watches_inputs = not careless
        if a.activity == 0:
            a.strategy = "passive"
    out = {}
    done = 0
    for day in (7, 30, 90):
        p.run(day - done)
        done = day
        volume = Counter()
        for minute, res, _, qty in p.w.trades:
            if minute >= (day - 7) * DAY:
                volume[res] += qty // LOT
        out[str(day)] = {
            "countries": [summary(p, cid) for cid in p.agents],
            "orders": dict(p.w.stats),
            "volume7": dict(volume),
        }
    reach = p.w.catalog.building("clinic").capacity["health_coverage"]
    out["days"] = [
        {
            "supplied": sum(d["health"] for d in today),
            "needed": reach * sum(d["clinics"] for d in today),
            "short": sum(d["health"] < reach * d["clinics"] * 9 // 10 for d in today),
            "profit": median(d["profit"] for d in today),
        }
        for today in zip(*(c.history for c in p.w.countries.values()), strict=True)
    ]
    out["hash"] = p.w.state_hash
    return out


def domestic_run(seed, developed=True):
    """Stage 2 as players will get it: no market, only an equal share of the reserve for each country."""
    p = Planet(seed, plan(48, seed))
    for a in p.agents.values():
        a.domestic = True
        a.offline = not developed
    out, done = {}, 0
    for day in (3, 14, 30, 60, 90):
        p.run(day - done)
        done, w = day, p.w
        out[str(day)] = [
            summary(p, cid)
            | {
                "built": c.completed,
                "upgraded": c.upgrades,
                "home": w.ledger[c.acct("home")],
                "idle": sorted(
                    b for b, s in buildings(w, c).items() if s["run"] < STILL and c.target.get(b, PPM)
                ),
            }
            for cid, c in w.countries.items()
        ]
    return out


def thin_run(seed, active):
    """The first players of a 48-country planet: how much trade is there with only a few of them?"""
    p = Planet(seed, plan(active, seed), slots=48)
    p.run(30)
    w = p.w
    lots = sum(t[3] for t in w.trades if t[0] >= 23 * DAY) / LOT / active
    return [
        summary(p, cid)
        | {
            "upgraded": c.upgrades,
            "no_medicine": sum(w.goods.have(c.acct(a), "medicine") for a in ("firm", "gov")) < LOT,
            "lots_week": lots,
        }
        for cid, c in w.countries.items()
    ]


def neighbours_run(seed, computers=7):
    """One player on a new planet, with the game's own computer-run countries around them."""
    p = Planet(seed, plan(1, seed), slots=48)
    for slot in range(1, computers + 1):
        rng = random.Random(f"{seed}:computer:{slot}")
        quality, position = location(rng, PLACES[(slot + seed) % 3]), rng.randrange(19)
        agents.appoint(p.w, p.w.activate(slot, f"n{slot:02d}", quality, position), STYLES[(slot + seed) % 5])
    p.run(30)
    w, c = p.w, p.w.countries["n00"]
    lots = sum(t[3] for t in w.trades if t[0] >= 23 * DAY) / LOT / (computers + 1)
    medicine = sum(w.goods.have(c.acct(a), "medicine") for a in ("firm", "gov"))
    return [summary(p, "n00") | {"upgraded": c.upgrades, "no_medicine": medicine < LOT, "lots_week": lots}]


def thin_table(rows) -> dict:
    return {
        "countries": len(rows),
        "solvent": share(rows, "solvent"),
        "covered": share(rows, "covered"),
        "stage3": round(100 * sum(c["stage"] >= 3 for c in rows) / len(rows), 1),
        "upgraded": share(rows, "upgraded"),
        "no_medicine": share(rows, "no_medicine"),
        "firm_m": round(median(c["firm"] for c in rows) / 10**8, 1),
        "lots_week": round(median(c["lots_week"] for c in rows)),
    }


def domestic_table(runs) -> dict:
    out = {}
    for day in runs[0]:
        rows = [c for run in runs for c in run[day]]
        idle = Counter(b for c in rows for b in c["idle"])
        out[day] = {
            "solvent": share(rows, "solvent"),
            "covered": share(rows, "covered"),
            **{f"stage{s}": round(100 * sum(c["stage"] >= s for c in rows) / len(rows), 1) for s in (2, 3)},
            "upgraded": round(100 * sum(c["upgraded"] > 0 for c in rows) / len(rows), 1),
            "profit_c": round(median(c["profit7"] for c in rows) / 100),
            "firm_m": round(median(c["firm"] for c in rows) / 10**8, 1),
            "firm_worst_m": round(min(c["firm"] for c in rows) / 10**8, 1),
            "gov_m": round(median(c["gov"] for c in rows) / 10**8, 1),
            "home_m": round(median(c["home"] for c in rows) / 10**8, 1),
            "welfare": round(median(c["welfare"] for c in rows) / 10_000, 1),
            "built": median(c["built"] for c in rows),
            "idle": {b: round(100 * n / len(rows), 1) for b, n in idle.most_common(6)},
        }
    return out


def offline_run(seed, days=2):
    """The same planet twice; in one of them, every third country is on autopilot for the last days."""
    result = {}
    for mode in ("manual", "preset"):
        p = Planet(seed, plan(24, seed))
        p.run(10)
        away = list(p.agents)[::3]
        for cid in away:
            if mode == "preset":
                p.agents[cid].leave(p.w)
        p.run(days)
        result[mode] = [
            {
                "welfare": p.w.countries[c].history[-1]["welfare"],
                "treasury": p.w.ledger[f"{c}:gov"],
                "companies": p.w.ledger[f"{c}:firm"],
                "covered": covered(p.w.countries[c].history[-days:]),
            }
            for c in away
        ]
    return result


def recovery_run(seed):
    """Day 10 shock to six countries: half a day of food, damaged farms, two days of firm cash."""
    p = Planet(seed, plan(24, seed))
    p.run(10)
    w, hit = p.w, list(p.agents)[::4]
    for cid in hit:
        c = w.countries[cid]
        food = w.goods.have(f"{cid}:firm", "food")
        w.goods.remove(f"{cid}:firm", "food", max(0, food - 500 * LOT), "shock")
        c.condition["farm"] = 700_000
        spare = w.ledger[f"{cid}:firm"] - 2 * c.history[-1]["firm_cost"]
        w.ledger.move("shock", f"{cid}:firm", "reserve", max(0, spare))
    p.run(7)
    rows = []
    for cid in hit:
        days = w.countries[cid].history[-7:]
        last = days[-1]
        rows.append(
            {
                "ok": covered([last]) and runway_ok(last) and last["defaults"] == 0,
                "strict": covered([last]) and last["firm"] >= days[0]["firm"],
                "covered": covered([last]),
                "firm_days": round(last["firm"] / last["firm_cost"], 2),
                "worst_food": min(d["food"] for d in days),
                "last_food": last["food"],
            }
        )
    return rows


def late_run(seed):
    """Sixteen founders and eight countries that join on day 30, compared at age 30."""
    people = plan(24, seed)
    p = Planet(seed, people[:16], slots=24)
    p.run(30)
    early = [summary(p, cid) for cid in p.agents]
    joiners = [p.join(*people[i]) for i in range(16, 24)]
    p.run(30)
    return {"early": early, "late": [summary(p, cid) for cid in joiners]}


def shock_run(seed, kind):
    """Five-day shocks from day 10, or a quarter of countries inactive throughout."""
    acts = (lambda i: 0.0 if i % 4 == 0 else 1.0) if kind == "inactive" else (lambda i: 1.0)
    p = Planet(seed, plan(24, seed, acts))
    for a in p.agents.values():
        if a.activity == 0:
            a.strategy = "passive"
    p.run(10)
    if kind == "freeze":  # no presidents, hence no orders, for five days
        p.w.run_until(p.w.minute + 5 * DAY)
    elif kind in ("energy", "drought"):
        bid, pct = {"energy": ("renewable_power", 75), "drought": ("farm", 70)}[kind]
        for c in p.w.countries.values():
            if kind == "energy" or p.profile[c.id] == "plains":
                c.quality[bid] = c.quality[bid] * pct // 100
        p.run(5)
        for c in p.w.countries.values():
            if kind == "energy" or p.profile[c.id] == "plains":
                c.quality[bid] = c.quality[bid] * 100 // pct
    else:
        p.run(5)
    p.run(15)
    rows = [summary(p, cid) for cid in p.agents]
    worst = [min(d[k] for d in c.history for k in NEEDS) for c in p.w.countries.values()]
    return {"rows": rows, "worst": worst}


def island_run(seed):
    """Doc 17 S3: six countries grow about 60% of their food and have no land for more; freight is tripled."""
    p = Planet(seed, plan(24, seed), rules=Rules(freight=3 * Rules().freight))
    islands = list(p.agents)[::4]
    for cid in islands:
        p.w.countries[cid].bld["farm"] = [6, 0, 0]
        layout.fill(p.w, p.w.countries[cid])
        p.agents[cid].arable = False
    p.run(30)
    rows = []
    for cid in islands:
        h = p.w.countries[cid].history
        rows.append(
            {
                "covered": covered(h),
                "end_covered": covered(h[-3:]),
                "solvent": solvent(h),
                "worst_food": min(d["food"] for d in h),
            }
        )
    return {"rows": rows, "orders": dict(p.w.stats)}


# --- analysis ---------------------------------------------------------------------------------------------


def share(rows, key) -> float:
    return round(100 * sum(bool(r[key]) for r in rows) / len(rows), 1)


def gap(groups: dict) -> float:
    mids = [median(v) for v in groups.values()]
    return round(100 * (max(mids) - min(mids)) / max(mids), 1)


def by(rows, key, value):
    out = defaultdict(list)
    for r in rows:
        out[r[key]].append(r[value])
    return dict(out)


def analyse(raw) -> dict:
    base = raw["main"]
    r = {d: [c for run in base for c in run[d]["countries"]] for d in ("7", "30", "90")}
    fill, before = {}, Counter()
    for d in ("7", "30", "90"):
        now = Counter()
        for run in base:
            now.update(run[d]["orders"])
        fill[d] = {
            res: {
                "wanted_lots": (now[f"wanted:{res}"] - before[f"wanted:{res}"]) // LOT,
                "arrived_lots": (now[f"arrived:{res}"] - before[f"arrived:{res}"]) // LOT,
            }
            for res in ("food", "medicine")
        }
        before = now

    def supply(first, last, runs=base):
        days = [d for run in runs for d in run["days"][first - 1 : last]]
        return round(100 * sum(d["supplied"] for d in days) / sum(d["needed"] for d in days), 1)

    def table(rows, key):
        return {
            str(k): {
                "n": len(v),
                "ndi": round(median(x["ndi"] for x in v), 1),
                "profit_c": round(median(x["profit7"] for x in v) / 100),
                "gdp_c": round(median(x["gdp"] for x in v) / 10**8, 2),
                "stage3": round(100 * sum(x["stage"] >= 3 for x in v) / len(v)),
                "solvent": share(v, "solvent"),
                "covered": share(v, "covered"),
                "gov_m": round(median(x["gov"] for x in v) / 10**8, 1),
                "firm_m": round(median(x["firm"] for x in v) / 10**8, 1),
                "gov_day_k": round(median(x["gov7"] for x in v) / 10**5),
                "home_day_k": round(median(x["home7"] for x in v) / 10**5),
                "tax": round(median(x["tax"] for x in v) / 10_000, 1),
                "health": round(median(x["health"] for x in v) / 10_000, 1),
                "home_m": round(median(x["home"] for x in v) / 10**8, 1),
            }
            for k in sorted({x[key] for x in rows})
            for v in [[x for x in rows if x[key] == k]]
        }

    away = [(m, p) for run in raw["offline"] for m, p in zip(run["manual"], run["preset"], strict=True)]
    parity = {
        k: round(100 * (median(p[k] for _, p in away) / median(m[k] for m, _ in away) - 1), 2)
        for k in ("welfare", "treasury", "companies")
    }
    parity["covered"] = share([p for _, p in away], "covered")
    hit = [x for run in raw["recovery"] for x in run]
    islands = [x for run in raw["island"] for x in run["rows"]]
    shipped = Counter()
    for run in raw["island"]:
        shipped.update(run["orders"])
    early = median(x["ndi"] for run in raw["late"] for x in run["early"])
    late = median(x["ndi"] for run in raw["late"] for x in run["late"])
    volume = {d: Counter() for d in ("7", "30", "90")}
    for run in base:
        for d in volume:
            volume[d].update(run[d]["volume7"])
    careless = {d: [c for run in raw["careless"] for c in run[d]["countries"]] for d in ("30", "90")}
    active = {d: [c for run in raw["activity"] for c in run[d]["countries"]] for d in ("30", "90")}
    return {
        "starts_ok": share(r["7"], "start_ok"),
        "solvent30": share(r["30"], "solvent"),
        "solvent90": share(r["90"], "solvent"),
        "strategy30": table(r["30"], "strategy"),
        "strategy90": table(r["90"], "strategy"),
        "place30": table(r["30"], "place"),
        "geo_gap30": gap(by(r["30"], "place", "ndi")),
        "site_gap30": gap(by(r["30"], "site", "ndi")),
        "site30": table(r["30"], "site"),
        "essential_orders": fill,
        "clinic_supply": {f"{a}-{b}": supply(a, b) for a, b in ((1, 7), (8, 30), (31, 90), (1, 30), (1, 90))},
        "by_day": {
            str(n): {
                "clinic_supply": supply(n, n),
                "countries_short": round(
                    100 * sum(run["days"][n - 1]["short"] for run in base) / len(r["90"]), 1
                ),
                "profit_c": round(median(run["days"][n - 1]["profit"] for run in base) / 100),
            }
            for n in range(1, 91)
        },
        "health90": round(median(x["health"] for x in r["90"]) / 10_000, 1),
        "volume": {d: dict(v.most_common()) for d, v in volume.items()},
        "offline": parity,
        "recovered": share(hit, "ok"),
        "recovered_strict": share(hit, "strict"),
        "recovered_needs": share(hit, "covered"),
        "recovery_food": round(median(x["last_food"] for x in hit) / 10_000, 1),
        "late": {"early": early, "late": late, "gap": round(100 * abs(early - late) / max(early, late), 1)},
        "careless": {
            "strategy30": table(careless["30"], "strategy"),
            "strategy90": table(careless["90"], "strategy"),
            "solvent90": share(careless["90"], "solvent"),
            "clinic_supply_1-30": supply(1, 30, raw["careless"]),
            "clinic_supply_31-90": supply(31, 90, raw["careless"]),
        },
        "activity30": table(active["30"], "activity"),
        "activity90": table(active["90"], "activity"),
        "shocks": {
            kind: {
                "worst_need": round(min(min(run["worst"]) for run in runs) / 10_000, 1),
                "covered": share([x for run in runs for x in run["rows"]], "covered"),
                "solvent": share([x for run in runs for x in run["rows"]], "solvent"),
            }
            for kind, runs in raw["shocks"].items()
        },
        "island": {
            **{k: share(islands, k) for k in ("covered", "end_covered", "solvent")},
            "median_worst_food": round(median(x["worst_food"] for x in islands) / 10_000, 1),
            "food_wanted_lots": shipped["wanted:food"] // LOT,
            "food_arrived_lots": shipped["arrived:food"] // LOT,
        },
        "contractor": {
            name: {
                k: round(median(c[k] for run in runs for c in run["90"]["countries"]) / 10**8, 1)
                for k in ("gov", "firm", "home")
            }
            | {"solvent": share([c for run in runs for c in run["90"]["countries"]], "solvent")}
            for name, runs in raw["contractor"].items()
        },
        "domestic": domestic_table(raw["domestic"]),
        "domestic_without_building": domestic_table(raw["quiet"]),
        "active_countries": {n: thin_table([c for r in runs for c in r]) for n, runs in raw["thin"].items()},
        "one_player_with_computers": {
            n: thin_table([c for r in runs for c in r]) for n, runs in raw["near"].items()
        },
        "repeatable": raw["repeat"]["hash"] == base[0]["hash"],
    }


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--seeds", type=int, default=30)
    args.add_argument("--workers", type=int, default=16)
    args.add_argument("--out", default="stage3.json")
    opt = args.parse_args()
    seeds, few = range(opt.seeds), range(max(1, opt.seeds // 3))
    with ProcessPoolExecutor(opt.workers) as pool:

        def go(fn, over, *extra):
            return [pool.submit(fn, s, *extra) for s in over]

        jobs = {
            "main": go(main_run, seeds),
            "activity": go(main_run, few, PPM, (0.0, 0.25, 0.5, 0.9)),
            "careless": go(main_run, few, PPM, None, True),
            "offline": go(offline_run, seeds),
            "recovery": go(recovery_run, seeds),
            "late": go(late_run, seeds),
            "island": go(island_run, seeds),
            "domestic": go(domestic_run, seeds),
            "quiet": go(domestic_run, few, False),
        }
        shocks = {k: go(shock_run, seeds, k) for k in ("energy", "drought", "freeze", "inactive")}
        margins = {f"{n}%": go(main_run, few, n * PPM // 100) for n in (0, 50)}
        thin = {n: go(thin_run, seeds, n) for n in (2, 4, 8, 16, 48)}
        near = {n: go(neighbours_run, range(3 * opt.seeds), n) for n in (0, 7)}
        repeat = pool.submit(main_run, 0)
        raw = {k: [f.result() for f in v] for k, v in jobs.items()}
        raw["shocks"] = {k: [f.result() for f in v] for k, v in shocks.items()}
        raw["contractor"] = {k: [f.result() for f in v] for k, v in margins.items()}
        raw["contractor"]["100%"] = raw["main"][: len(few)]
        raw["thin"] = {k: [f.result() for f in v] for k, v in thin.items()}
        raw["near"] = {k: [f.result() for f in v] for k, v in near.items()}
        raw["repeat"] = repeat.result()
    result = {"rules": Rules().version, "rules_hash": Rules().hash, "seeds": opt.seeds, **analyse(raw)}
    OUT.mkdir(exist_ok=True)
    (OUT / opt.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
