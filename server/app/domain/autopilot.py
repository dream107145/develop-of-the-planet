"""Rules a president switches on before leaving (doc 03 section 2, decision T4 of the Stage 3 plan).

It buys what runs low, sells what is left over, pauses factories without materials and starts approved
projects. It works through the same market and building rules as a player and never passes the given limits.
It cannot borrow, change taxes or sign contracts, because nothing here calls those commands.
"""

from . import construction, market
from .economy import capacity, storage_capacity, stored
from .errors import RuleError
from .rules import DAY, HOUR, LOT, PPM

EMPTY = {"until": 0, "rules": [], "pause": False, "plan": [], "plan_cap": 0, "plan_day": [0, 0], "paused": {}}
MOST_RULES, MOST_STEPS = 20, 10
SMALLEST = LOT // 10  # do not bother the market with less


def settings(c) -> dict:
    return EMPTY | c.autopilot


def save(w, c, on: bool, rules: list[dict], pause: bool, plan: list[dict], plan_cap: int) -> None:
    """Replace the settings. Switching on, or saving while on, gives permission for the next days."""
    if len(rules) > MOST_RULES or len(plan) > MOST_STEPS:
        raise RuleError("OVER_CAP", f"at most {MOST_RULES} rules and {MOST_STEPS} building projects")
    old, clean, seen = settings(c), [], {}
    for x in rules:
        kind, res = x["kind"], x["res"]
        if kind not in ("buy", "sell") or res not in tradable(w):
            raise RuleError("RULE_FORBIDDEN", "that good is not traded")
        if (kind, res) in seen:
            raise RuleError("CONFLICT", f"there are two rules to {kind} {res}")
        market.check_price(w, res, x["price"])
        rule = {"kind": kind, "res": res, "price": x["price"], "low": x["low"]}
        if x["low"] < 0:
            raise RuleError("INVALID_UNIT")
        if kind == "buy":
            if x["high"] <= x["low"] or x["cap"] <= 0 or x["actor"] not in ("firm", "gov"):
                raise RuleError("INVALID_UNIT", f"check the amounts and the daily limit for {res}")
            rule |= {"high": x["high"], "cap": x["cap"], "actor": x["actor"], "reserve": bool(x["reserve"])}
        before = next((r for r in old["rules"] if (r["kind"], r["res"]) == (kind, res)), {})
        rule |= {
            "day": before.get("day", 0),
            "spent": before.get("spent", 0),
            "order": before.get("order", 0),
        }
        rule |= {"order_day": before.get("order_day", -1), "problem": ""}
        seen[kind, res] = rule
        clean.append(rule)
    for (kind, res), rule in seen.items():
        if kind == "sell" and ("buy", res) in seen and rule["low"] < seen["buy", res]["high"]:
            raise RuleError("CONFLICT", f"the rules for {res} would sell what they have just bought")
    steps = []
    for x in plan:
        w.catalog.building(x["type"])
        if x["from_level"] not in (-1, 0, 1) or x["price"] <= 0:
            raise RuleError("INVALID_UNIT", "check the building plan")
        steps.append({"type": x["type"], "from_level": x["from_level"], "price": x["price"], "problem": ""})
    if steps and plan_cap <= 0:
        raise RuleError("INVALID_UNIT", "the building plan needs a daily limit")
    keep = {r["order"] for r in clean}
    _withdraw(w, c, [r for r in old["rules"] if r["order"] not in keep])
    if not on or not pause:
        _wake(c, old)
    c.autopilot = {
        "until": w.minute + w.rules.autopilot_days * DAY if on else 0,
        "rules": clean,
        "pause": pause,
        "plan": steps,
        "plan_cap": plan_cap,
        "plan_day": old["plan_day"],
        "paused": old["paused"],
    }
    if not on:
        _withdraw(w, c, clean)


def tradable(w) -> list[str]:
    """What can be made and used at the moment. The catalog also holds goods of later stages."""
    return [*w.rules.starter_goods, "consumer_goods"]


def _withdraw(w, c, rules: list[dict]) -> None:
    for rule in rules:
        if any(o.id == rule["order"] and o.cid == c.id for o in w.orders):
            market.cancel_order(w, c.id, rule["order"])
        rule["order"] = 0


def _wake(c, auto: dict) -> None:
    """Give paused factories back the staffing that the president had chosen."""
    for bid, target in auto["paused"].items():
        c.target[bid] = target
    auto["paused"] = {}


def run(w) -> None:
    """Every hour, for every country whose president has given permission. The order changes each hour."""
    ids = list(w.countries)
    first = w.minute // HOUR % max(1, len(ids))
    for cid in ids[first:] + ids[:first]:
        c = w.countries[cid]
        if not c.autopilot.get("until"):
            continue
        auto = c.autopilot
        if w.minute >= auto["until"]:
            _withdraw(w, c, auto["rules"])
            _wake(c, auto)
            auto["until"] = 0
            c.note(w.minute, "auto_end")
            continue
        for rule in auto["rules"]:
            if rule["day"] != w.minute // DAY:
                rule["day"], rule["spent"] = w.minute // DAY, 0
            try:
                rule["problem"] = (_buy if rule["kind"] == "buy" else _sell)(w, c, rule) or ""
            except RuleError as error:
                rule["problem"] = error.detail or error.code
        if auto["pause"]:
            _pause(w, c, auto)
        if auto["plan"]:
            _build(w, c, auto)


def _stock(w, c, res: str) -> int:
    return sum(w.goods.have(c.acct(a), res) for a in ("firm", "gov"))


def _coming(w, c, res: str) -> int:
    return sum(o.left for o in w.orders if (o.cid, o.res, o.side) == (c.id, res, "buy")) + sum(
        s.qty for s in w.shipments if (s.buyer, s.res) == (c.id, res)
    )


def _buy(w, c, rule: dict) -> str | None:
    res, price, account = rule["res"], rule["price"], c.acct(rule["actor"])
    there = _stock(w, c, res) + _coming(w, c, res)
    if there >= rule["low"]:
        return None
    # The most that a lot can cost with the fee and the longest route.
    each = price + price * w.rules.match_fee // PPM + 10 * w.rules.freight + 2
    left = min(rule["cap"] - rule["spent"], w.ledger[account])
    room = storage_capacity(w, c) - stored(w, c) - c.incoming
    want = rule["high"] - there
    qty = min(want, max(0, left - 2) * LOT // each, max(0, room))
    if qty < min(want, SMALLEST):
        if room < SMALLEST:
            return "storage is full"
        return (
            "today's limit is used up"
            if rule["cap"] - rule["spent"] <= w.ledger[account]
            else "not enough money"
        )
    before = w.ledger[account]
    offered = any(o.res == res and o.side == "sell" and o.cid != c.id and o.price <= price for o in w.orders)
    if not offered:  # wait near the usual price instead of inviting everyone to ask for the highest
        price = min(price, max(_usual(w, res), w.catalog.resources[res].price))
    share = min(qty, market.reserve_share(w, c, res), w.goods.have(market.RESERVE, res))
    from_reserve = rule["reserve"] and not offered and share > 0
    if from_reserve and market.reserve_quote(w, res, LOT)["price"] <= rule["price"]:
        market.buy_from_reserve(w, c, res, share, rule["actor"])
        qty = share
    else:
        total = qty * each // LOT + 2
        rule["order"] = market.place(w, c.id, rule["actor"], res, "buy", price, qty, total, hours=6)
        rule["order_day"] = w.minute // DAY
    spent = before - w.ledger[account]
    rule["spent"] += spent  # money set aside counts too, so the limit can never be passed
    _news(w, c, rule, "auto_buy", qty, spent)
    return None


def _usual(w, res: str) -> int:
    return next((t[2] for t in reversed(w.trades) if t[1] == res), w.catalog.resources[res].price)


def money_back(w, c, order) -> None:
    """Money that returns from an order on the same day can be used again today."""
    for rule in c.autopilot.get("rules", ()):
        if rule["order"] == order.id and rule.get("order_day") == rule["day"] == w.minute // DAY:
            rule["spent"] -= order.escrow


def renews(c, order) -> bool:
    """An autopilot order that ends unfilled is placed again, so it is no news."""
    rule = next((r for r in c.autopilot.get("rules", ()) if r["order"] == order.id), None)
    if rule:
        rule["again"] = True
    return rule is not None


def _news(w, c, rule: dict, kind: str, qty: int, money: int = 0) -> None:
    if not rule.pop("again", False):
        c.note(w.minute, kind, qty, money, res=rule["res"])


def _sell(w, c, rule: dict) -> str | None:
    res = rule["res"]
    if any(o.id == rule["order"] for o in w.orders):
        return None
    qty = w.goods.have(c.acct("firm"), res) - rule["low"]
    if qty < LOT:
        return None
    bids = [o.price for o in w.orders if o.res == res and o.side == "buy" and o.cid != c.id]
    best = max(bids, default=0)
    price = best if best >= rule["price"] else max(rule["price"], _usual(w, res))
    rule["order"] = market.place(w, c.id, "firm", res, "sell", price, qty, hours=6)
    _news(w, c, rule, "auto_sell", qty)
    return None


def _needs(w, c, bid: str) -> dict[str, int]:
    """Stored goods that this building type uses in a day at full staff."""
    full = capacity(w, c, bid) * c.quality.get(bid, 1000)
    inputs = w.catalog.buildings[bid].inputs
    return {r: n * full // 10**7 for r, n in inputs.items() if w.catalog.resources[r].storable}


def factories(w, c) -> list[str]:
    cat = w.catalog.buildings
    return [
        b
        for b in c.bld
        if c.count(b) and cat[b].owner == "firm" and b != "transport_terminal" and _needs(w, c, b)
    ]


def _pause(w, c, auto: dict) -> None:
    for bid in factories(w, c):
        have = {r: (w.goods.have(c.acct("firm"), r), n) for r, n in _needs(w, c, bid).items()}
        if (
            bid not in auto["paused"]
            and c.target.get(bid, PPM)
            and any(h < n // 24 for h, n in have.values())
        ):
            auto["paused"][bid] = c.target.get(bid, PPM)
            c.target[bid] = 0
            c.note(w.minute, "auto_pause", type=bid)
        elif bid in auto["paused"] and all(h >= n for h, n in have.values()):
            c.target[bid] = auto["paused"].pop(bid)
            c.note(w.minute, "auto_resume", type=bid)


def _build(w, c, auto: dict) -> None:
    today, spent = auto["plan_day"]
    if today != w.minute // DAY:
        spent = 0
    step = auto["plan"][0]
    q = construction.quote(w, c, step["type"], step["from_level"])
    if q["cost"] > step["price"]:
        step["problem"] = "the price is above your limit"
    elif spent + q["cost"] > auto["plan_cap"]:
        step["problem"] = "today's limit for building is used up"
    else:
        try:
            construction.start(w, c, step["type"], step["from_level"])
        except RuleError as error:
            step["problem"] = error.detail or error.code
        else:
            spent += q["cost"]
            auto["plan"].pop(0)
            c.note(w.minute, "auto_build", money=q["cost"], type=step["type"], level=step["from_level"] + 2)
    auto["plan_day"] = [w.minute // DAY, spent]


def suggest(w, c) -> list[dict]:
    """Sensible rules for this country: a few days of everything it uses, and the rest for sale."""
    use = {"food": c.population * LOT // 1000}
    makes = set()
    for bid in c.bld:
        if c.count(bid) and bid != "transport_terminal":
            for res, n in _needs(w, c, bid).items():
                use[res] = use.get(res, 0) + n
            makes |= {r for r in w.catalog.buildings[bid].outputs if r in tradable(w)}
    rules = []
    for res in tradable(w):
        need, price = use.get(res, 0), w.catalog.resources[res].price
        if need:
            low, high = (2 * need, 3 * need) if res == "food" else (3 * need, 6 * need)
            most = price * (150 if res in ("food", "medicine") else 125) // 100
            most = min(most, market.price_limits(w, res)[1])
            cap = -(-(high - low) * (most * 102 // 100 + 10 * w.rules.freight) // LOT)
            # Only clinics use medicine at the start, and the treasury keeps their stock.
            actor = "gov" if res == "medicine" else "firm"
            rules.append(
                {
                    "kind": "buy",
                    "res": res,
                    "low": low,
                    "high": high,
                    "price": most,
                    "cap": cap,
                    "actor": actor,
                }
                | {"reserve": res in ("food", "medicine")}
            )
        if res in makes:
            keep = max(100 * LOT if res != "food" else 0, 8 * need if res != "food" else 4 * need)
            rules.append({"kind": "sell", "res": res, "low": keep, "price": price * 9 // 10})
    return rules
