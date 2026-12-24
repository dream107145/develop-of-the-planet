"""What a president can act on, and why things go wrong. Every number comes from the saved simulation."""

import asyncio
from uuid import UUID

from app.domain import construction, diagnosis, economy, layout, market, towns
from app.domain.rules import DAY, HOUR, LOT, PPM
from app.repositories.planets import latest
from app.services import autopilot, goals, trade
from app.services.commands import OWNER, finish_hours, land_of, name, own_country

# Paid at the moment of a decision, so at midnight these belong to the new day, not to the one just closed.
DECIDED = ("activation", "project escrow", "project refund", "order escrow", "refund", "credit refund")
DECIDED += ("contract deposit", "contract payment", "contract penalty", "contract refund")
SCREENS = {"input": "stock", "deposit": "production", "storage": "stock", "workers": "people"}
SCREENS |= {"money": "recovery"}


def _lots(table: dict[str, int]) -> dict[str, float]:
    return {k: v / LOT for k, v in table.items()}


async def management(conn, user_id: UUID, charter_id: UUID) -> dict:
    planet_id, cid = await own_country(conn, user_id, charter_id)
    w = await latest(conn, planet_id)
    c = w.countries[cid]
    land = await land_of(conn, charter_id)
    border, signs = land["border"], land["signs"]
    # More places than plots: the client leaves out those that its rivers and lakes cover.
    # Slow the first time for each country, so it must not hold up the other players.
    spots = await asyncio.to_thread(layout.places, border, land["center"], signs, w.rules.plots * 13 // 10)
    names = await trade.partners(conn, planet_id)
    state = describe(w, c)
    return state | {
        "plot_places": spots,
        "towns": [
            {
                "id": t["id"],
                "name": t["name"],
                "x": t["x"],
                "y": t["y"],
                "project": t["project"] or None,
                "places": await asyncio.to_thread(layout.town_places, border, (t["x"], t["y"]), signs),
            }
            for t in c.towns
        ],
        "messages": trade.messages(w, c, names),
        "next_steps": goals.next_steps(w, c, land["focus"], state["warnings"]),
    }


def describe(w, c) -> dict:
    r, cat = w.rules, w.catalog
    hour, state = diagnosis.next_hour(w, c), diagnosis.buildings(w, c)
    flows = diagnosis.daily_flows(w, c, state)
    buildings = [_building(w, c, bid, hour, s) for bid, s in state.items()]
    last = c.history[-1] if c.history else None
    limit = economy.credit_limit(w, c)
    jobs = {bid: n for bid, n in hour["jobs"].items() if n}
    upkeep = {o: economy.upkeep_per_day(w, c, o) for o in OWNER}
    return {
        "minute": w.minute,
        "stage": c.stage,
        "progress": _progress(w, c, last),
        "money_minor": {
            "treasury": w.ledger[c.acct("gov")],
            "companies": w.ledger[c.acct("firm")],
            "households": w.ledger[c.acct("home")],
            "projects": w.ledger[c.acct("projects")],
            "public_debt": c.debt,
        },
        "catalog": [_offer(w, c, bid) for bid in cat.buildings],
        "buildings": buildings,
        "projects": _projects(w, c),
        "queue_hours": {
            "used": sum(p.minutes - p.done for p in c.projects) // HOUR,
            "limit": r.queue_minutes // HOUR,
        },
        "plots": {
            "used": economy.plots_used(w, c),
            "total": r.plots,
            "without_extra_cost": r.admin_free_plots,
        },
        "new_town": _new_town(w, c),
        "on_plots": [
            {"plot": int(n), "type": t, "level": level, "project": project or None}
            for n, (t, level, project) in sorted(c.plots.items(), key=lambda kv: int(kv[0]))
        ],
        "stock": {
            k: {
                "have_lots": f["have"] / LOT,
                "reserved_lots": w.goods.reserved[c.acct("firm")].get(k, 0) / LOT,
                "made_lots": f["made"] / LOT,
                "used_lots": f["used"] / LOT,
                "days_left": None if f["days_left"] is None else f["days_left"] / 100,
                "price_minor": c.prices[k],
            }
            for k, f in flows.items()
            if cat.resources[k].kind == "stock" and (any(list(f.values())[:3]) or k in r.starter_goods)
        },
        "storage_lots": _lots({"used": economy.stored(w, c), "capacity": economy.storage_capacity(w, c)}),
        "deposits_lots": _lots(c.deposits),
        "network_percent": {k: v * 100 / PPM for k, v in hour["cover"].items()},
        "reserve": [_reserve(w, c, res) for res in r.starter_goods],
        "arriving": [
            {"resource": s.res, "lots": s.qty / LOT, "in_minutes": s.arrive - w.minute}
            for s in w.shipments
            if s.buyer == c.id
        ],
        "policies": {
            "income_tax": {
                "percent": c.income_tax * 100 / PPM,
                "next_percent": None if c.tax_next < 0 else c.tax_next * 100 / PPM,
                "max_percent": r.income_tax_max * 100 / PPM,
            }
        },
        "credit": {
            "debt_minor": c.debt,
            "limit_minor": limit,
            "left_minor": 0 if c.defaults else max(0, limit - c.debt),
            "missed_payments": c.defaults,
            "interest_percent_per_day": r.credit_rate * 100 / PPM,
            "for": ["food", "medicine", "fuel"],
        },
        "people": {
            "population": c.population,
            "workforce": c.population // 2,
            "jobs": [{"type": bid, "posts": n} for bid, n in sorted(jobs.items(), key=lambda j: -j[1])],
            "upkeep_workers": sum(upkeep.values()) // r.wage,
            "builders": hour["crews"] * r.crew,
            "free_workers": hour["free_workers"],
            "wage_minor": r.wage,
            "productivity_percent": c.productivity * 100 / PPM,
            "coverage": _coverage(w, c, state),
            "welfare_weights": economy.WELFARE,
        },
        "autopilot": autopilot.describe(w, c),
        "warnings": _warnings(w, c, buildings, flows, hour),
    }


def _new_town(w, c) -> dict:
    q = towns.quote(w, c)
    return {
        "have": len(c.towns),
        "most": w.rules.towns,
        "price_minor": q["cost"],
        "hours": q["minutes"] // HOUR,
        "places": layout.TOWN_PLOTS,
        "from_capital": layout.TOWN_FROM_CAPITAL,
        "from_town": layout.TOWN_FROM_TOWN,
    }


def _building(w, c, bid: str, hour: dict, state: dict) -> dict:
    b = w.catalog.buildings[bid]
    full = economy.capacity(w, c, bid) * c.quality.get(bid, 1000)  # 10,000,000 is one level 1 building

    def rates(table: dict[str, int], share: int = PPM) -> dict[str, float]:
        return {k: v * full * share // (10**7 * PPM) / LOT for k, v in table.items()}

    posts = economy.full_posts(w, c, bid)
    limits = [
        {"why": x["why"], "resource": x.get("resource"), "percent": x["share"] * 100 / PPM, "text": _why(x)}
        for x in state["limits"]
    ]
    return {
        "type": bid,
        "owner": OWNER[b.owner],
        "count": c.count(bid),
        "levels": c.bld[bid],
        "upgrading": c.upgrading.get(bid, [0, 0, 0]),
        "running_percent": state["run"] * 100 / PPM,
        "limits": limits,
        "target_percent": c.target.get(bid, PPM) * 100 / PPM,
        "condition_percent": c.condition.get(bid, PPM) * 100 / PPM,
        "quality_percent": c.quality.get(bid, 1000) / 10,
        "posts": {"filled": hour["jobs"].get(bid, 0), "full": posts},
        "wages_minor_per_day": hour["jobs"].get(bid, 0) * w.rules.wage,
        "upkeep_minor_per_day": sum(
            n * b.upkeep * p // 100 for n, p in zip(c.bld[bid], w.rules.level_upkeep, strict=True)
        ),
        "full_inputs_lots": rates(b.inputs | b.deposits),
        "inputs_lots": rates(b.inputs | b.deposits, state["run"]),
        "full_outputs_lots": rates(b.outputs),
        "outputs_lots": rates(b.outputs, state["run"]),
        "capacity": {k: v * full * state["run"] // (10**7 * PPM) for k, v in b.capacity.items()},
    }


def _why(limit: dict) -> str:
    share, res = limit["share"] // 10_000, name(limit.get("resource", ""))
    match limit["why"]:
        case "staffing":
            return f"You set staffing to {share}%."
        case "workers":
            return "There are not enough free workers."
        case "money":
            return "There is no money left for wages."
        case "condition":
            return f"Worn down to {share}% because upkeep was not paid."
        case "shortages":
            return f"People work at {share}% because their basic needs are not met."
        case "deposit":
            return f"The {res} deposit is used up."
        case "storage":
            return "Storage is full."
    if share < 1:
        return f"There is no {res}."
    return f"There is only {share}% of the {res} it needs."


def _offer(w, c, bid: str) -> dict:
    b, q = w.catalog.buildings[bid], construction.quote(w, c, bid)
    missing = [d for d in b.deposits if d not in c.deposits]
    locked = None
    if missing:
        locked = f"Your country has no {name(missing[0])} deposit."
    elif c.stage < q["stage"]:
        locked = f"Needs civilization stage {q['stage']}. You are at stage {c.stage}."
    return {
        "type": bid,
        "stage": q["stage"],
        "payer": OWNER[q["payer"]],
        "price_minor": q["cost"],
        "hours": q["minutes"] // HOUR,
        "materials_lots": _lots(q["materials"]),
        "inputs_lots": _lots(b.inputs | b.deposits),
        "outputs_lots": _lots(b.outputs),
        "capacity": b.capacity,
        "workers": b.workers,
        "have": c.count(bid),
        "locked": locked,
    }


def _projects(w, c) -> list[dict]:
    ready = finish_hours(w, c)
    return [
        {
            "id": p.id,
            "type": p.type,
            "from_level": p.from_level,
            "payer": OWNER[p.payer],
            "price_minor": p.cost,
            "spent_minor": p.paid_home + p.paid_firm,
            "refund_minor": p.cost - p.paid_home - p.paid_firm,
            "hours": p.minutes // HOUR,
            "hours_done": p.done // HOUR,
            "ready_in_hours": ready[n],
            "materials_lots": _lots(p.materials),
            "used_lots": _lots(p.used),
        }
        for n, p in enumerate(c.projects)
    ]


def _reserve(w, c, res: str) -> dict:
    q = market.reserve_quote(w, res, LOT)
    return {
        "resource": res,
        "price_minor": q["price"],
        "all_in_minor": q["value"] + q["fee"] + q["freight"],
        "left_lots": min(market.reserve_share(w, c, res), w.goods.have(market.RESERVE, res)) / LOT,
        "share_lots": w.rules.starter_goods[res] * w.rules.reserve_goods_share // PPM / LOT,
    }


def _coverage(w, c, state: dict) -> dict:
    """People that clinics and schools can serve now."""
    out = {}
    for bid, kind in (("clinic", "health_coverage"), ("education_center", "education_coverage")):
        run = state.get(bid, {}).get("run", 0)
        people = w.catalog.buildings[bid].capacity[kind] * economy.capacity(w, c, bid) // 10_000
        out[bid] = min(c.population, people * run // PPM)
    return out


def _progress(w, c, last: dict | None) -> dict:
    """What the next civilization stage asks for (doc 16), with what is already true."""
    basics = last is not None and min(last[k] for k in ("food", "water", "power", "shelter")) >= 900_000
    steps = [("At least 90% of food, water, housing and power needs were met yesterday", basics)]
    if c.stage == 1:
        steps += [
            ("Finish one new building", c.completed + c.upgrades > 0),
            ("Buy or sell something and have it delivered", c.trades > 0),
        ]
    elif c.stage == 2:
        chain = ("steel", "cement", "medicine", "consumer_goods", "machinery")
        made = [k for k in chain if c.day.get(f"made:{k}")]
        grown = last is not None and last["gdp"] * 100 >= w.baseline_gdp * 110
        paid = last is not None and w.ledger[c.acct("gov")] >= 3 * last["gov_cost"]
        steps = [
            (
                f"Make two of steel, cement, medicine, consumer goods, machinery (now {len(made)})",
                len(made) > 1,
            ),
            ("Produce 10% more than a new country", grown),
            ("Keep three days of public spending in the treasury", paid),
        ]
    else:
        steps = []
    return {
        "next_stage": c.stage + 1 if steps else None,
        "days_in_a_row": c.streak,
        "days_needed": 3,
        "steps": [{"text": t, "done": d} for t, d in steps],
    }


def _warnings(w, c, buildings: list[dict], flows: dict, hour: dict) -> list[dict]:
    """Shortages with their cause and the screen that fixes them, worst first."""
    out = []

    def warn(level: str, text: str, screen: str, **about) -> None:
        out.append({"level": level, "text": text, "screen": screen, **about})

    for b in buildings:
        causes = [x for x in b["limits"] if x["why"] != "staffing"]
        if not causes or b["target_percent"] == 0:
            continue
        cause = min(causes, key=lambda x: x["percent"])
        title = name(b["type"]).capitalize()
        still = b["running_percent"] < 1
        text = f"{title}: standing still. " if still else f"{title}: running at {b['running_percent']:.0f}%. "
        screen = SCREENS.get(cause["why"], "economy")
        if cause["resource"] in ("power", "water"):
            screen = "build"
        level = "critical" if b["type"] in ("farm", "water_plant", "renewable_power") else "warning"
        warn(level, text + cause["text"], screen, type=b["type"], resource=cause["resource"])
    for res, f in flows.items():
        days = f["days_left"]
        if days is None or days >= (300 if res == "food" else 1000):
            continue
        if not f["have"] and res != "food":
            continue  # the buildings that need it have already said so
        level = "critical" if res == "food" and days < 100 else "warning"
        text = f"{name(res).capitalize()} runs out in {days / 100:.1f} days."
        if not f["have"]:
            text = f"There is no {name(res)} left."
        makers = [b for b in buildings if b["full_outputs_lots"].get(res)]
        slow = next((b for b in makers if b["limits"]), None)
        if slow:
            text += f" {name(slow['type']).capitalize()}: {slow['limits'][0]['text']}"
        elif makers:
            text += f" You use {f['used'] / LOT:,.0f} lots a day and make {f['made'] / LOT:,.0f}."
        else:
            text += " Your country does not make any."
        warn(level, text, "production" if slow else "stock", resource=res)
    left = c.autopilot.get("until", 0) - w.minute
    if 0 < left <= DAY:
        warn("warning", f"The autopilot stops in {left // HOUR} hours.", "autopilot")
    if c.projects and not hour["crews"]:
        warn("warning", "Building has stopped: there are no free workers.", "people")
    if c.defaults:
        warn("critical", "The treasury missed a debt payment. No new credit until it can pay.", "recovery")
    gov, cost = w.ledger[c.acct("gov")], c.history[-1]["gov_cost"] if c.history else 0
    if cost and gov < 3 * cost:
        warn("critical", f"The treasury has money for {gov / cost:.1f} days.", "recovery")
    return sorted(out, key=lambda n: ("critical", "warning").index(n["level"]))


# --- ledger


async def ledger(conn, user_id: UUID, charter_id: UUID, days: int = 7) -> dict:
    """For each account and day: opening balance, every kind of payment, closing balance. They add up."""
    async with conn.transaction(isolation="repeatable_read", readonly=True):
        planet_id, cid = await own_country(conn, user_id, charter_id)
        names = {f"{cid}:{a}": label for a, label in (OWNER | {"home": "households"}).items()}
        minute = await conn.fetchval("SELECT minute FROM planets WHERE id = $1", planet_id)
        today = minute // DAY + 1
        balances = await conn.fetch(
            "SELECT name, balance FROM accounts WHERE planet_id = $1 AND name = ANY($2)",
            planet_id,
            list(names),
        )
        rows = await conn.fetch(
            """SELECT p.account, t.memo, sum(p.amount)::bigint AS amount,
                      (CASE WHEN t.memo = ANY($3) THEN t.minute ELSE t.minute - 1 END) / 1440 + 1 AS day
               FROM ledger_postings p
               JOIN ledger_transactions t ON (t.planet_id, t.id) = (p.planet_id, p.transaction_id)
               WHERE p.planet_id = $1 AND p.account = ANY($2) AND t.minute >= $4
               GROUP BY p.account, t.memo, day ORDER BY abs(sum(p.amount)) DESC, t.memo""",
            planet_id,
            list(names),
            list(DECIDED),
            (today - days) * DAY,
        )
    out = {}
    for row in balances:
        close, mine = row["balance"], [r for r in rows if r["account"] == row["name"]]
        first = max(1, today - days + 1, min((r["day"] for r in mine), default=today))
        table = []
        for day in range(today, first - 1, -1):
            lines = [
                {"for": r["memo"], "minor": r["amount"]} for r in mine if r["day"] == day and r["amount"]
            ]
            start = close - sum(x["minor"] for x in lines)
            table.append({"day": day, "opening_minor": start, "closing_minor": close, "lines": lines})
            close = start
        out[names[row["name"]]] = table
    return {"today": today, "accounts": out}
