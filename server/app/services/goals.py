"""What to do next: a few suggestions from the country's own situation and its focus (doc 16 section 1).

They are advice. Following them earns nothing by itself, and ignoring them costs nothing.
"""

from app.domain import score
from app.services.commands import name

MOST = 3
FIRST_BUILDING = {"food": "farm", "industry": "warehouse", "trade": "transport_terminal"}
WHY = {
    "farm": "More food is always wanted, at home and abroad.",
    "warehouse": "Industry needs room for its materials.",
    "transport_terminal": "It handles 1,000 more lots of deliveries a day.",
    "medicine_lab": "Clinics need medicine every day, and few countries make it.",
    "consumer_workshop": "People like to buy these goods, so your companies earn at home.",
    "cement_mill": "Every larger building needs cement.",
    "steel_mill": "Steel is needed for most buildings and sells well.",
}
FACTORIES = {
    "food": ("medicine_lab", "consumer_workshop"),
    "industry": ("cement_mill", "steel_mill"),
    "trade": ("consumer_workshop", "cement_mill"),
}
NEEDS = {
    "food": "farm",
    "water": "water_plant",
    "power": "renewable_power",
    "shelter": "housing_district",
}
SERVICES = {"health": "clinic", "education": "education_center"}
ORDER = {  # which part of the score fits a focus best
    "food": ("services", "upgrades", "contracts"),
    "industry": ("upgrades", "contracts", "services"),
    "trade": ("contracts", "upgrades", "services"),
}


def next_steps(w, c, focus: str, warnings: list[dict]) -> list[dict]:
    """The most useful steps first. Each names the screen, and a building type where one is meant.

    The screen "build" is the catalog; "building" is a building that already stands.
    """
    urgent = sum(x["level"] == "critical" for x in warnings)
    out = []
    if urgent:
        text = "Solve the urgent problem" if urgent == 1 else f"Solve {urgent} urgent problems"
        out.append(_step(text, "Nothing else helps your people as much now.", "recovery"))
    last = c.history[-1] if c.history else None
    out += _stage(w, c, focus, last)
    more = {"services": _services, "upgrades": _upgrades, "contracts": _contracts}
    for kind in ORDER[focus]:
        out += more[kind](w, c, last)
    if c.autopilot.get("until", 0) <= w.minute:
        out.append(
            _step(
                "Switch on the autopilot",
                "It buys what runs low while you are away, within limits.",
                "autopilot",
            )
        )
    return out[:MOST]


def _step(text: str, why: str, screen: str, bid: str | None = None) -> dict:
    return {"text": text, "why": why, "screen": screen, "type": bid}


def _planned(c, bid: str) -> bool:
    return any(p.type == bid for p in c.projects)


def _build(bid: str, why: str) -> dict:
    article = {"renewable_power": "", "education_center": "an "}.get(bid, "a ")
    return _step(f"Build {article}{name(bid)}", why, "build", bid)


def _stage(w, c, focus: str, last: dict | None) -> list[dict]:
    """What the next civilization stage still lacks."""
    out = []
    if last:
        for need, bid in NEEDS.items():
            if last[need] < 900_000 and not _planned(c, bid):
                out.append(_build(bid, f"Yesterday only {last[need] // 10_000}% of this need was met."))
    if c.stage == 1:
        if c.completed + c.upgrades == 0 and not c.projects:
            bid = FIRST_BUILDING[focus]
            out.append(_build(bid, WHY[bid]))
        if c.trades == 0 and not any(s.buyer == c.id for s in w.shipments):
            why = "Stage 2 needs one finished trade. Buy what you lack, or sell what you have too much of."
            out.append(_step("Make your first trade", why, "market"))
    elif c.stage == 2:
        out += _industry(w, c, focus)
        cost = last["gov_cost"] if last else 0
        if w.ledger[c.acct("gov")] < 3 * cost and c.income_tax < w.rules.income_tax_max:
            why = "The treasury holds less than three days of public spending."
            out.append(_step("Raise the income tax a little", why, "policies"))
    return out


def _industry(w, c, focus: str) -> list[dict]:
    goods = ("steel", "cement", "medicine", "consumer_goods", "machinery")
    if sum(bool(c.day.get(f"made:{k}")) for k in goods) > 1:
        return []
    makers = [
        b.id for b in w.catalog.buildings.values() if set(b.outputs) & set(goods) and b.stage <= c.stage
    ]
    idle = [
        bid
        for bid in makers
        if c.count(bid)
        and not any(c.day.get(f"made:{res}") for res in w.catalog.buildings[bid].outputs)
        and c.minute > c.activated
    ]
    if idle:
        why = "It makes nothing yet today. See what it is missing."
        return [_step(f"Get your {name(idle[0])} running", why, "building", idle[0])]
    choice = [bid for bid in FACTORIES[focus] if not c.count(bid) and not _planned(c, bid)]
    return [_build(choice[0], WHY[choice[0]] + " Stage 3 needs two such goods.")] if choice else []


def _services(w, c, last: dict | None) -> list[dict]:
    if last is None:
        return []
    worst = min(SERVICES, key=lambda k: last[k])
    bid = SERVICES[worst]
    covered = last[worst] // 10_000
    if covered >= 90 or _planned(c, bid):
        return []
    why = f"Only {covered}% of the people are served. Better {worst} raises welfare. The treasury pays."
    return [_build(bid, why)]


def _upgrades(w, c, last: dict | None) -> list[dict]:
    have, wanted = score.upgraded_kinds(c), w.rules.score_upgrades
    if c.stage < 3 or have >= wanted:
        return []
    fresh = [
        b
        for b in w.catalog.buildings
        if c.count(b) and not sum(c.bld[b][1:]) and not _planned(c, b) and w.catalog.buildings[b].stage <= 2
    ]
    if not fresh:
        return []
    bid = max(fresh, key=lambda b: (w.catalog.buildings[b].owner == "firm", -c.count(b)))
    why = f"Different kinds of better buildings count for technology: {have} of {wanted} so far."
    return [_step(f"Upgrade a {name(bid)}", why, "building", bid)]


def _contracts(w, c, last: dict | None) -> list[dict]:
    wanted = w.rules.score_contract_partners
    if c.stage < w.rules.contract_stage or len(c.pacts) >= wanted:
        return []
    why = (
        f"Kept contracts with {wanted} different players count fully for diplomacy. You have {len(c.pacts)}."
    )
    return [_step("Agree on deliveries with another player", why, "contracts")]
