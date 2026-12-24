"""The planet of the closed alpha (Stage 5, J2): 24 computer-run countries, 24 players of mixed activity.

    python -m simulation_lab.alpha [--seeds 30] [--workers 14]

Writes simulation_lab/reports/stage5.json. Same seeds and rules always give the same results.
"""

import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from statistics import median

from app.domain import agents
from app.domain.geography import location
from app.domain.rules import DAY, LOT, Rules

from .experiments import OUT, PLACES, STYLES, covered, plan, share, solvent, summary
from .planet import Planet

PLAYERS = COMPUTERS = 24
ACTIVITY = (0.0, 0.25, 0.5, 0.9)  # how often a player looks after the country, from never to nearly always


def alpha_run(seed, computers=COMPUTERS, days=(30, 90)) -> dict:
    p = Planet(seed, plan(PLAYERS, seed, lambda i: ACTIVITY[(i + seed) % 4]), slots=PLAYERS + COMPUTERS)
    for a in p.agents.values():
        if a.activity == 0:
            a.strategy = "passive"
    for slot in range(PLAYERS, PLAYERS + computers):
        rng = random.Random(f"{seed}:computer:{slot}")
        quality, position = location(rng, PLACES[(slot + seed) % 3]), rng.randrange(19)
        agents.appoint(p.w, p.w.activate(slot, f"n{slot:02d}", quality, position), STYLES[(slot + seed) % 5])
    out, done, w = {}, 0, p.w
    for day in days:
        p.run(day - done)  # checks money, goods and escrow at the end
        done = day
        traded = sum(t[3] for t in w.trades if t[0] >= (day - 7) * DAY) // LOT
        out[str(day)] = {
            "players": [summary(p, cid) for cid in p.agents],
            "computers": [state(c) for c in w.countries.values() if c.computer],
            "lots_week": traded,
        }
    out["hash"] = w.state_hash
    return out


def state(c) -> dict:
    """What `summary` says about a player, as far as it exists for a computer-run country."""
    return {
        "covered": covered(c.history),
        "solvent": solvent(c.history),
        "stage": c.history[-1]["stage"],
        "gov": c.history[-1]["gov"],
        "firm": c.history[-1]["firm"],
    }


def table(rows) -> dict:
    out = {
        "n": len(rows),
        "solvent": share(rows, "solvent"),
        "covered": share(rows, "covered"),
        "stage3": round(100 * sum(r["stage"] >= 3 for r in rows) / len(rows), 1),
        "gov_m": round(median(r["gov"] for r in rows) / 10**8, 1),
        "firm_m": round(median(r["firm"] for r in rows) / 10**8, 1),
    }
    return out | ({"ndi": round(median(r["ndi"] for r in rows), 1)} if "ndi" in rows[0] else {})


def analyse(runs) -> dict:
    out = {}
    for day in ("30", "90"):
        players = [r for run in runs for r in run[day]["players"]]
        out[day] = {
            "players": table(players),
            "by_activity": {str(a): table([r for r in players if r["activity"] == a]) for a in ACTIVITY},
            "lots_week": round(median(run[day]["lots_week"] for run in runs)),
        }
        if computers := [r for run in runs for r in run[day]["computers"]]:
            out[day]["computers"] = table(computers)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--workers", type=int, default=14)
    args = parser.parse_args()
    seeds = range(1, args.seeds + 1)
    with ProcessPoolExecutor(args.workers) as pool:
        full = [pool.submit(alpha_run, s) for s in seeds]
        alone = [pool.submit(alpha_run, s, 0) for s in seeds]
        again = pool.submit(alpha_run, 1)
        full, alone = [f.result() for f in full], [f.result() for f in alone]
        same = again.result()["hash"] == full[0]["hash"]
    rules = Rules()
    report = {
        "rules": rules.version,
        "rules_hash": rules.hash,
        "seeds": args.seeds,
        "with_computers": analyse(full),
        "players_alone": analyse(alone),
        "repeatable": same,
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "stage5.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
