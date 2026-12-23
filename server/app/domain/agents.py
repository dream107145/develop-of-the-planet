"""Scripted presidents. They use the same commands as a human and see only their own country.

The simulation lab plays whole planets with them. In the game they lead the computer-run countries.
"""

import random

from . import autopilot
from . import economy as eco
from .construction import quote
from .errors import RuleError
from .market import reserve_share
from .rules import HOUR, LOT, PPM, C

# Building targets in build order. Each plan has the two processing industries that stage 3 asks for.
STRATEGIES = {
    "agri": ["farm", "consumer_workshop", "farm", "timber_mill", "medicine_lab", "farm"],
    "metals": ["farm", "iron_mine", "fuel_works", "steel_mill", "consumer_workshop", "machine_factory"],
    "builder": ["farm", "quarry", "cement_mill", "timber_mill", "consumer_workshop", "machine_factory"],
    "care": ["farm", "timber_mill", "medicine_lab", "consumer_workshop", "fuel_works", "medicine_lab"],
    "balanced": ["farm", "timber_mill", "quarry", "consumer_workshop", "cement_mill", "medicine_lab"],
}
MAKES = {
    "farm": "food",
    "timber_mill": "timber",
    "quarry": "stone",
    "iron_mine": "iron_ore",
    "fuel_works": "fuel",
    "steel_mill": "steel",
    "cement_mill": "cement",
    "machine_factory": "machinery",
    "medicine_lab": "medicine",
    "consumer_workshop": "consumer_goods",
}


EVERY = 12 * HOUR


def run(w) -> None:
    """Twice a day, every computer-run country acts, in a different order each time."""
    if w.minute % EVERY:
        return
    mine = [c for c in w.countries.values() if c.computer]
    random.Random(f"{w.seed}:{w.minute}").shuffle(mine)  # nobody is always first in the queue
    for c in mine:
        act(w, c)


def appoint(w, c, strategy: str) -> None:
    """Hand a new country to the computer. Everything it remembers is saved with the country."""
    c.computer = {"strategy": strategy, "ask": {}, "stocked": {}}
    act(w, c)


def act(w, c) -> None:
    agent = Agent(c.id, c.computer["strategy"], w.seed)
    agent.ask, agent.stocked = c.computer["ask"], c.computer["stocked"]
    agent.act(w)


class Agent:
    def __init__(self, cid: str, strategy: str, seed: int, activity: float = 1.0):
        self.cid, self.strategy, self.activity = cid, strategy, activity
        self.rng = random.Random(f"{seed}:{cid}")
        self.ask: dict[str, int] = {}  # percent of reference price
        self.stocked: dict[str, int] = {}
        self.offline = False
        self.care_cap = 5  # enough for everyone
        self.trim_utilities = True
        self.watches_inputs = (
            True  # False: a careless player who staffs and expands industries without inputs
        )
        self.domestic = False  # True: no market, only this country's share of the reserve (Stage 2)
        self.away = False  # True: only the country's autopilot acts
        self.arable = True  # False: no land for more farms
        self.n = 0

    # --- helpers

    def do(self, w, command: str, **args) -> bool:
        self.n += 1
        try:
            w.submit(f"{w.minute}-{self.n}", self.cid, command, **args)
            return True
        except RuleError:
            return False

    def firm_day_cost(self, w, c) -> int:
        posts = sum(eco.full_posts(w, c, b) for b in c.bld if w.catalog.buildings[b].owner == "firm")
        return posts * w.rules.wage + eco.upkeep_per_day(w, c, "firm")

    def buy(self, w, c, res, qty, premium, actor="firm", credit=False, essential=False) -> None:
        """Bid at a premium over reference, with an all-in limit covering the fee and the longest route."""
        have = w.goods.have(c.acct("firm"), res) + w.goods.have(c.acct("gov"), res)
        if self.domestic or credit or have < LOT or c.trades == 0:  # the reserve is the safety net
            safe = min(qty, reserve_share(w, c, res))
            if safe > 0 and self.do(w, "purchase", res=res, qty=safe, actor=actor, credit=credit):
                qty -= safe
        if self.domestic:
            return
        if qty < 1000:
            return
        price = w.catalog.resources[res].price * premium // 100
        per_lot = price + price // 100 + 1 + w.rules.freight * 10
        self.do(
            w,
            "order",
            actor=actor,
            res=res,
            side="buy",
            price=price,
            qty=qty,
            max_total=qty * per_lot // LOT + 1,
            hours=12,
            credit=credit,
            essential=essential,
        )

    # --- decisions, twice a day

    def act(self, w) -> None:
        c = w.countries[self.cid]
        if self.strategy == "passive" or self.away or self.rng.random() >= self.activity:
            return
        needs = self.input_needs(w, c)
        self.cover_essentials(w, c)
        self.stock_inputs(w, c, needs)
        wanted = [] if self.offline else self.develop(w, c)
        self.staff(w, c)
        self.sell_surplus(w, c, needs, wanted)
        if not self.offline:
            self.public_services(w, c)

    def leave(self, w) -> None:
        """Switch the real autopilot on with the rules that it suggests, and go."""
        rules = autopilot.suggest(w, w.countries[self.cid])
        w.submit(
            f"away-{w.minute}", self.cid, "autopilot", on=True, rules=rules, pause=True, plan=[], plan_cap=0
        )
        self.away = True

    def input_needs(self, w, c) -> dict[str, int]:
        needs: dict[str, int] = {}
        for bid in c.bld:
            b = w.catalog.buildings[bid]
            if bid == "transport_terminal" or b.owner == "gov" or c.target.get(bid, PPM) == 0:
                continue
            for res, rate in b.inputs.items():
                if w.catalog.resources[res].storable:
                    needs[res] = needs.get(res, 0) + rate * eco.capacity(w, c, bid) // 10_000
        return needs

    def cover_essentials(self, w, c) -> None:
        food = w.goods.have(c.acct("firm"), "food")
        cover = food * 100 // c.population
        if cover < 200:
            urgent = cover < 100
            qty = min(c.population * 2 - food, 900 * LOT)
            rich = w.ledger[c.acct("firm")] > qty * 3
            self.buy(w, c, "food", qty, 150 if urgent else 115, essential=True)
            if urgent and not rich:
                self.buy(w, c, "food", c.population // 2, 160, actor="gov", credit=True, essential=True)
        clinics = c.count("clinic")
        medicine = w.goods.have(c.acct("firm"), "medicine") + w.goods.have(c.acct("gov"), "medicine")
        lab = c.count("medicine_lab") and self.input_cover(w, c, "medicine_lab") >= 1  # it can work
        goal = clinics * 2 * 10 * LOT
        if medicine < goal and not lab:
            self.buy(w, c, "medicine", goal, 155, actor="gov", essential=True)
        if c.trades == 0:  # one real delivery is part of the stage 2 milestone
            self.buy(w, c, "medicine", 3 * LOT, 155)

    def stock_inputs(self, w, c, needs) -> None:
        for res, per_day in needs.items():
            have = w.goods.have(c.acct("firm"), res)
            made = sum(self.output(w, c, b) for b in c.bld if MAKES.get(b) == res)
            if have < 3 * per_day and made < per_day:
                self.buy(w, c, res, min(5 * per_day - have, 500 * LOT), 118)

    def output(self, w, c, bid) -> int:
        b = w.catalog.buildings[bid]
        rate = next(iter(b.outputs.values()), 0)
        return rate * eco.capacity(w, c, bid) // 10_000 * c.quality.get(bid, 1000) // 1000

    def staff(self, w, c) -> None:
        """Match staffing to need: idle unsold plants, and trim farms and utilities that overproduce."""
        for bid, res in MAKES.items():
            if bid == "farm" or not c.count(bid):
                continue
            days = w.goods.have(c.acct("firm"), res) / max(1, self.output(w, c, bid))
            now = c.target.get(bid, PPM)
            if days > 6 and now:
                self.do(w, "staffing", type=bid, target=0)
            elif days < 3 and not now:
                self.do(w, "staffing", type=bid, target=PPM)
        if self.watches_inputs:
            for bid in ("steel_mill", "cement_mill", "machine_factory", "medicine_lab", "consumer_workshop"):
                if c.count(bid) and c.target.get(bid, PPM):
                    self.set_staff(w, c, bid, max(0.1, self.input_cover(w, c, bid)))
        cover = w.goods.have(c.acct("firm"), "food") / c.population
        share = 0.95 if cover > 5 else 1.03 if cover > 3.5 else 9
        self.set_staff(w, c, "farm", c.population * share / max(1, self.output(w, c, "farm")))
        # Trim idle utility posts only when firms are losing money and households have savings to live on.
        if c.history and self.trim_utilities:
            losing = c.history[-1]["profit"] < 0 and w.ledger[c.acct("home")] > 25_000_000 * C
            poor = w.ledger[c.acct("home")] < 15_000_000 * C
            load = self.utility_load(w, c)
            for bid, res in (("renewable_power", "power"), ("water_plant", "water")):
                if poor:
                    self.set_staff(w, c, bid, 1)
                elif losing or c.target.get(bid, PPM) < PPM:
                    self.set_staff(w, c, bid, load[res] * 1.06 / max(1, self.output(w, c, bid)))

    def input_cover(self, w, c, bid) -> float:
        """Days of full production that the scarcest stored input allows."""
        inputs = w.catalog.buildings[bid].inputs
        full = eco.capacity(w, c, bid) / 10_000
        return min(
            w.goods.have(c.acct("firm"), res) / max(1, rate * full)
            for res, rate in inputs.items()
            if w.catalog.resources[res].storable
        )

    def set_staff(self, w, c, bid, share: float) -> None:
        target = min(PPM, int(share * 100 + 1) * PPM // 100)
        if target != c.target.get(bid, PPM):
            self.do(w, "staffing", type=bid, target=target)

    def utility_load(self, w, c) -> dict[str, int]:
        load = {"power": c.population, "water": c.population}
        for bid in c.bld:
            for res in load:
                load[res] += w.catalog.buildings[bid].inputs.get(res, 0) * eco.capacity(w, c, bid) // 10_000
        return load

    def cost_percent(self, w, bid) -> int:
        """Running cost as a percent of output value at reference prices: the lowest sensible asking price."""
        b, res = w.catalog.buildings[bid], w.catalog.resources
        cost = b.workers * w.rules.wage + b.upkeep + sum(q * res[k].price // LOT for k, q in b.inputs.items())
        return -(-cost * 100 // sum(q * res[k].price // LOT for k, q in b.outputs.items()))

    def sell_surplus(self, w, c, needs, wanted) -> None:
        if self.domestic:
            return
        keep = {"food": 5 * c.population // 2, "fuel": 30 * LOT, "machinery": 8 * LOT}
        keep["medicine"] = c.count("clinic") * 2 * 15 * LOT
        for res in ("timber", "stone", "cement", "steel"):
            keep[res] = 100 * LOT
        for res, qty in wanted:
            keep[res] = max(keep.get(res, 0), qty * 2)
        for res in w.rules.starter_goods | {"consumer_goods": 0}:
            have = w.goods.have(c.acct("firm"), res)
            spare = have - keep.get(res, 0) - 5 * needs.get(res, 0)
            if res == "consumer_goods":
                spare = have - 100 * LOT
            if spare < LOT:
                continue
            ask = self.ask.get(res, 104)
            ask = ask - 3 if have >= self.stocked.get(res, have + 1) else ask + 2
            maker = next(b for b, made in MAKES.items() if made == res)
            self.ask[res] = min(150, max(50, self.cost_percent(w, maker), ask))
            self.stocked[res] = have
            price = w.catalog.resources[res].price * self.ask[res] // 100
            qty = min(spare, 400 * LOT)
            self.do(w, "order", actor="firm", res=res, side="sell", price=price, qty=qty, hours=12)

    def next_building(self, w, c) -> str | None:
        cat = w.catalog.buildings
        if eco.stored(w, c) > eco.storage_capacity(w, c) * 7 // 10:
            return "warehouse"
        load = self.utility_load(w, c)
        for bid, res in (("renewable_power", "power"), ("water_plant", "water")):
            pending = 150 * LOT * sum(p.type == bid for p in c.projects)
            if self.output(w, c, bid) + pending < load[res] + 60 * LOT:
                return bid
        have = {b: c.count(b) - c.starter.get(b, 0) + sum(p.type == b for p in c.projects) for b in cat}
        steps = [
            b
            for b in STRATEGIES[self.strategy]
            if (self.arable or b != "farm") and all(d in c.deposits for d in cat[b].deposits)
        ]
        for bid in steps:
            if have[bid] > 0:
                have[bid] -= 1
            elif cat[bid].stage <= c.stage:
                return bid
        if c.stage == 2:  # stuck: try another industry
            for bid in ("medicine_lab", "consumer_workshop", "cement_mill", "steel_mill"):
                if not c.count(bid) and not any(p.type == bid for p in c.projects):
                    return bid
        # Plan finished: add to whatever sells at or above reference, or never leaves a surplus to export.
        for bid in dict.fromkeys(steps):
            res = MAKES[bid]
            stock = w.goods.have(c.acct("firm"), res)
            short = stock < 3 * c.population if bid == "farm" else stock < 2 * self.output(w, c, bid)
            busy = c.target.get(bid, PPM) == PPM
            if self.watches_inputs and any(
                w.goods.have(c.acct("firm"), i) < rate
                for i, rate in cat[bid].inputs.items()
                if w.catalog.resources[i].storable
            ):
                if "timber" in cat[bid].inputs and "forest" in c.deposits:
                    mills = c.count("timber_mill") + sum(p.type == "timber_mill" for p in c.projects)
                    if mills < 3 and w.goods.have(c.acct("firm"), "timber") < cat[bid].inputs["timber"]:
                        return "timber_mill"
                continue
            if (
                c.stage >= cat[bid].stage
                and self.ask.get(res, 104) >= 104
                and short
                and busy
                and c.count(bid) < 25
            ):
                return bid
        return None

    def develop(self, w, c) -> list[tuple[str, int]]:
        if len(c.projects) >= 2:
            return []
        bid = self.next_building(w, c)
        if bid is None:
            return self.upgrade(w, c)
        q = quote(w, c, bid)
        if w.ledger[c.acct("firm")] < q["cost"] + 8 * self.firm_day_cost(w, c):
            return []
        if not self.do(w, "build", type=bid):
            self.buy_materials(w, c, q["materials"])
        return list(q["materials"].items())

    def buy_materials(self, w, c, materials) -> None:
        for res, qty in materials.items():
            self.buy(w, c, res, qty - w.goods.have(c.acct("firm"), res), 155 if res == "machinery" else 125)

    def upgrade(self, w, c) -> list[tuple[str, int]]:
        if c.stage < 3:
            return []
        kinds = dict.fromkeys([*STRATEGIES[self.strategy], "renewable_power", "water_plant", "warehouse"])
        # First every kind once, because the score counts different kinds; then whatever sells well.
        for bid in sorted(kinds, key=lambda b: sum(c.bld.get(b, (0, 0, 0))[1:]) > 0):
            if c.bld.get(bid, (0,))[0] and (bid not in MAKES or self.ask.get(MAKES[bid], 104) >= 100):
                q = quote(w, c, bid, 0)
                if w.ledger[c.acct("firm")] > q["cost"] + 8 * self.firm_day_cost(w, c):
                    if not self.do(w, "upgrade", type=bid, level=0):
                        self.buy_materials(w, c, q["materials"])
                    return list(q["materials"].items())
        return []

    def set_tax(self, w, c) -> None:
        """Daily: raise tax if the treasury falls and households are rich; lower it when they are poor."""
        last, home = c.history[-1], w.ledger[c.acct("home")]
        rate = c.income_tax
        if last["gov_cost"] > last["receipts"] and home > 50_000_000 * C:
            rate += 10_000
        elif home < 30_000_000 * C and rate > w.rules.income_tax:
            rate -= 10_000
        rate = min(rate, w.rules.income_tax_max)
        if rate != c.income_tax:
            self.do(w, "income_tax", rate=rate)

    def public_services(self, w, c) -> None:
        """Open clinics and schools while the treasury can carry the added cost for 60 days."""
        if not c.history:
            return
        if w.minute % 1440 == 0:
            self.set_tax(w, c)
        if len(c.projects) >= 3:
            return
        last = c.history[-1]
        burn = max(0, last["gov_cost"] - last["receipts"]) + 85_000 * C
        if w.ledger[c.acct("gov")] > 60 * burn + 20_000_000 * C:
            bid = "clinic" if c.count("clinic") <= c.count("education_center") else "education_center"
            if c.count(bid) < self.care_cap:
                self.do(w, "build", type=bid)
