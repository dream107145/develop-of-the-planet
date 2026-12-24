"""The planetary market as one country sees it. Prices and amounts are public; who placed an order is not."""

import json
from uuid import UUID

from app.domain import contracts, economy, market
from app.domain.autopilot import tradable
from app.domain.errors import RuleError
from app.domain.market import RESERVE
from app.domain.rules import DAY, HOUR, LOT, PPM
from app.repositories import planets
from app.services.commands import OWNER, attempt, name, open_country, own_country

LEVELS = 8  # prices shown on each side of the order book
FARTHEST = 10  # hubs; money for the longest route is set aside and what is left comes back


async def partners(conn, planet_id: UUID) -> dict[str, dict]:
    """How to show each country: {simulation id: {slot, name, flag}}."""
    rows = await conn.fetch(
        """SELECT id, slot, country_name, flag, computer FROM charters
           WHERE planet_id = $1 AND country_name IS NOT NULL""",
        planet_id,
    )
    out = {
        planets.country_id(r["slot"]): {
            "slot": r["slot"],
            "name": r["country_name"] + (" (computer)" if r["computer"] else ""),
            "computer": r["computer"],
            "flag": json.loads(r["flag"]),
        }
        for r in rows
    }
    return out | {RESERVE: {"slot": None, "name": "Planetary reserve", "flag": None, "computer": False}}


async def trade(conn, user_id: UUID, charter_id: UUID) -> dict:
    planet_id, cid = await own_country(conn, user_id, charter_id)
    w = await planets.latest(conn, planet_id)
    return describe(w, w.countries[cid], await partners(conn, planet_id))


def describe(w, c, names: dict[str, dict]) -> dict:
    handling = market.handling_capacity(w, c)
    return {
        "minute": w.minute,
        "goods": [_good(w, c, res) for res in tradable(w)],
        "orders": [
            {
                "id": o.id,
                "resource": o.res,
                "side": o.side,
                "price_minor": o.price,
                "lots": o.qty / LOT,
                "left_lots": o.left / LOT,
                "reserved_minor": o.escrow,
                "payer": OWNER[o.actor],
                "hours_left": max(0, o.expires - w.minute) // HOUR,
            }
            for o in w.orders
            if o.cid == c.id
        ],
        "orders_limit": w.rules.open_orders,
        "shipments": [
            {
                "id": s.id,
                "resource": s.res,
                "lots": s.qty / LOT,
                "incoming": s.buyer == c.id,
                "partner": names[s.seller if s.buyer == c.id else s.buyer],
                "value_minor": s.value,
                "minutes": max(0, s.arrive - w.minute),
                "hubs": market.distance(w, s.seller, s.buyer),
            }
            for s in w.shipments
            if c.id in (s.buyer, s.seller)
        ],
        "contracts": [_contract(w, c, k, names) for k in w.contracts if c.id in (k.seller, k.buyer)],
        "contract_terms": {
            "stage": w.rules.contract_stage,
            "most_days": w.rules.contract_days,
            "deposit_percent": w.rules.contract_deposit * 100 / PPM,
            "misses": w.rules.contract_misses,
            "offer_days": w.rules.offer_days,
        },
        "countries": [
            names[o.id]
            | {
                "hubs": market.distance(w, c.id, o.id),
                "can_sign": o.stage >= w.rules.contract_stage and not o.computer,
                "reliability_percent": round(100 * o.contracts_met / o.contracts_due)
                if o.contracts_due
                else None,
            }
            for o in w.countries.values()
            if o is not c
        ],
        "terminal_lots": {"used_today": c.handled / LOT, "per_day": handling / LOT},
        "storage_free_lots": _room(w, c) / LOT,
        "fee_percent": w.rules.match_fee * 100 / PPM,
        "freight_minor_per_hub": w.rules.freight,
    }


def _contract(w, c, k, names: dict[str, dict]) -> dict:
    cost, selling = contracts.costs(w, k), k.seller == c.id
    deposit = contracts.penalty(w, k)
    return {
        "id": k.id,
        "partner": names[k.buyer if selling else k.seller],
        "selling": selling,
        "resource": k.res,
        "lots": k.qty / LOT,
        "price_minor": k.price,
        "days": k.days,
        "active": k.start >= 0,
        "mine": k.offered_by == c.id,
        "payer": None if selling else OWNER[k.actor],
        "delivered": k.delivered,
        "missed": k.missed,
        "hours_left": max(0, k.until - w.minute) // HOUR,  # to the next delivery, or for an answer
        "per_day_minor": cost["value"] + cost["freight"] // 2 if selling else cost["total"],
        "deposit_minor": deposit * k.days,
        "miss_minor": deposit,
        "leave_minor": deposit * min(k.days - k.delivered - k.missed, w.rules.contract_misses),
    }


async def _partner(conn, planet_id: UUID, slot: int) -> str:
    taken = "SELECT FROM charters WHERE planet_id = $1 AND slot = $2 AND country_name IS NOT NULL"
    if await conn.fetchrow(taken, planet_id, slot) is None:
        raise RuleError("NOT_FOUND", "There is no such country.")
    return planets.country_id(slot)


async def contract_args(conn, user_id: UUID, charter_id: UUID, slot: int, terms: dict) -> dict:
    planet_id, _ = await own_country(conn, user_id, charter_id)
    return {"partner": await _partner(conn, planet_id, slot), **terms}


async def preview_contract(conn, user_id: UUID, charter_id: UUID, args: dict) -> dict:
    w, c, now = await open_country(conn, user_id, charter_id)
    problem = attempt(w, c, "contract_offer", now=now, **args)
    if problem:
        return {"problem": problem}
    names = await partners(conn, (await own_country(conn, user_id, charter_id))[0])
    return _contract(w, c, w.contracts[-1], names) | {"problem": None}


def _room(w, c) -> int:
    return max(0, economy.storage_capacity(w, c) - economy.stored(w, c) - c.incoming)


def _good(w, c, res: str) -> dict:
    low, high = market.price_limits(w, res)
    past = [t for t in w.trades if t[1] == res]
    day_ago = [t for t in past if t[0] <= w.minute - DAY]
    today = [t for t in past if t[0] > w.minute - DAY]
    last = past[-1][2] if past else None
    sells = [o for o in w.orders if o.res == res and o.side == "sell"]
    buys = [o for o in w.orders if o.res == res and o.side == "buy"]
    return {
        "resource": res,
        "reference_minor": w.catalog.resources[res].price,
        "lowest_minor": low,
        "highest_minor": high,
        "last_minor": last,
        "change_percent": round(100 * (last / day_ago[-1][2] - 1), 1) if last and day_ago else None,
        "traded_lots": sum(t[3] for t in today) / LOT,
        "have_lots": w.goods.have(c.acct("firm"), res) / LOT,
        "sell": _book(w, c, sells),
        "buy": _book(w, c, buys),
        "days": _days(past),
    }


def _book(w, c, orders: list) -> list[dict]:
    """Open orders by price, best first. `all_in_minor` is what a lot costs you with fee and transport."""
    selling = bool(orders) and orders[0].side == "sell"
    levels: dict[tuple, dict] = {}
    for o in orders:
        hubs = 0 if o.cid == c.id else market.distance(w, c.id, o.cid)
        row = levels.setdefault(
            (o.price, hubs),
            {
                "price_minor": o.price,
                "hubs": hubs,
                "lots": 0,
                "mine": hubs == 0,
                "all_in_minor": all_in(w, o.price, LOT, hubs) if selling and hubs else None,
            },
        )
        row["lots"] += o.left / LOT
    return sorted(levels.values(), key=lambda x: (x["price_minor"] * (1 if selling else -1), x["hubs"]))[
        :LEVELS
    ]


def _days(past: list) -> list[dict]:
    """Average price and amount for each day with trades."""
    days: dict[int, list[int]] = {}
    for minute, _, price, qty in past:
        total = days.setdefault(minute // DAY + 1, [0, 0])
        total[0] += price * qty
        total[1] += qty
    return [{"day": d, "price_minor": v // q, "lots": q / LOT} for d, (v, q) in sorted(days.items())]


def all_in(w, price: int, qty: int, hubs: int) -> int:
    value = qty * price // LOT
    return value + value * w.rules.match_fee // PPM + qty * w.rules.freight * hubs // LOT


def order_args(w, res: str, side: str, qty: int, price: int, actor: str, hours: int, credit: bool) -> dict:
    args = {"actor": actor, "res": res, "side": side, "price": price, "qty": qty, "hours": hours}
    if side == "sell":
        return args
    return args | {"credit": credit, "max_total": all_in(w, price, qty, FARTHEST) + 1}


async def preview_order(conn, user_id: UUID, charter_id: UUID, **wish) -> dict:
    """What would happen now: how much is traded at once, what it costs, and what waits for a partner."""
    w, c, now = await open_country(conn, user_id, charter_id)
    res, side, qty = wish["res"], wish["side"], wish["qty"]
    if res not in tradable(w):
        return {"problem": {"code": "RULE_FORBIDDEN", "message": f"{name(res).capitalize()} is not traded."}}
    args = order_args(w, **wish)
    count, last = w.trade_count, w.last_id
    problem = attempt(w, c, "order", now=now, **args)
    sent = [s for s in w.shipments if s.id > last]
    trades = w.trades[len(w.trades) - (w.trade_count - count) :]
    mine = next((o for o in w.orders if o.id > last), None)
    done = sum(s.qty for s in sent)
    total = {k: sum(getattr(s, k) for s in sent) for k in ("value", "fee", "freight")}
    return {
        "resource": res,
        "side": side,
        "lots": qty / LOT,
        "price_minor": wish["price"],
        "payer": OWNER[wish["actor"]],
        "at_once_lots": done / LOT,
        "average_price_minor": total["value"] * LOT // done if done else None,
        "prices_minor": sorted({t[2] for t in trades}),
        "goods_minor": total["value"],
        "fee_minor": total["fee"],
        "freight_minor": total["freight"],
        "total_minor": sum(total.values()),
        "waits_lots": mine.left / LOT if mine else 0,
        "reserved_minor": mine.escrow if mine else 0,
        "most_minor": args.get("max_total"),
        "hours": wish["hours"],
        "problem": problem,
    }


def messages(w, c, names: dict[str, dict]) -> list[dict]:
    """The country's latest events in words, newest first."""
    return [
        {"number": e["n"], "hour": e["hour"], "kind": e["kind"], **_message(e, names)}
        for e in reversed(c.events)
    ]


def _message(e: dict, names: dict[str, dict]) -> dict:
    res, money = name(e.get("res", "")), f"{e['money'] / 100:,.0f} C"
    lots = f"{e['qty'] / LOT:,.4g} {'lot' if e['qty'] == LOT else 'lots'} of {res}"
    who = names.get(e.get("partner"), {}).get("name", "")
    contract, auto = {"screen": "contracts"}, {"screen": "autopilot"}
    match e["kind"]:
        case "arrived":
            return {"text": f"{lots} arrived from {who}, for {money} in all.", "screen": "stock"}
        case "sold":
            return {"text": f"{lots} reached {who}. Your companies received {money}.", "screen": "market"}
        case "lost":
            return {
                "text": f"{lots} from {who} were lost on the way. You got {money} back.",
                "screen": "market",
            }
        case "expired":
            side = "buy" if e["side"] == "buy" else "sell"
            return {"text": f"Your order to {side} {lots} has ended without a partner.", "screen": "market"}
        case "offer":
            return {"text": f"{who} offers you a contract about {lots} a day.", **contract}
        case "accepted":
            return {"text": f"{who} accepted your contract about {lots} a day.", **contract}
        case "declined":
            return {"text": f"{who} declined your contract about {res}.", **contract}
        case "ignored":
            return {"text": f"{who} did not answer your offer about {res} in time.", **contract}
        case "missed":
            mine = e["fault"] != e["partner"]
            text = f"You paid {who} {money}." if mine else f"{who} paid you {money}."
            return {
                "text": f"A delivery of {lots} was missed{' because of you' if mine else ''}. {text}",
                **contract,
            }
        case "finished":
            return {"text": f"Your contract with {who} about {res} is complete.", **contract}
        case "failed":
            return {"text": f"Your contract with {who} about {res} ended after too many misses.", **contract}
        case "ended":
            by = "You" if e["by"] != e["partner"] else who
            other = who if by == "You" else "you"
            return {"text": f"{by} left the contract with {other} about {res}.", **contract}
        case "review":
            return {
                "text": f"Your trade with {who} looks unusual, so a person will look at it. Until then, "
                "contracts with them earn no points. Nothing is taken from you.",
                "screen": "",
            }
        case "reviewed":
            result = "is fine. Contracts count again" if e["fine"] else "was unfair. Contracts do not count"
            return {"text": f"The check is done: your trade with {who} {result}.", "screen": ""}
        case "medal":
            place = {1: "Gold", 2: "Silver", 3: "Bronze"}[e["place"]]
            return {"text": f"{place} medal for {e['board']} in season {e['season']}!", "screen": "profile"}
        case "auto_buy":
            return {"text": f"Autopilot: ordered {lots} for {money} at most.", **auto}
        case "auto_sell":
            return {"text": f"Autopilot: offered {lots} for sale.", **auto}
        case "auto_pause":
            return {"text": f"Autopilot: paused the {name(e['type'])}. Materials are missing.", **auto}
        case "auto_resume":
            return {"text": f"Autopilot: started the {name(e['type'])} again.", **auto}
        case "auto_build":
            return {"text": f"Autopilot: started building a {name(e['type'])} for {money}.", **auto}
        case "auto_end":
            return {"text": "The autopilot has stopped, because its permission ended.", **auto}
        case "town":
            return {
                "text": f"The new town of {e['name']} is ready. You can build there now.",
                "screen": "build",
            }
        case "built":
            what = name(e["type"]).capitalize()
            level = e["level"]
            return {
                "text": f"{what} finished." if level < 2 else f"{what} is now level {level}.",
                "screen": "projects",
            }
    return {"text": e["kind"], "screen": ""}
