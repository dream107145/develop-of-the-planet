"""Seeded planets with three location profiles, and the loop that runs agents against the engine."""

import random

from app.content import load_catalog
from app.domain.errors import RuleError
from app.domain.geography import location
from app.domain.rules import DAY, HOUR, PPM, Rules
from app.domain.world import World

from .agents import Agent


class Planet:
    def __init__(self, seed, plan, slots=None, rules=None):
        """plan: list of (strategy, profile, activity)."""
        self.w = World(rules or Rules(), load_catalog(), slots or len(plan), seed)
        self.seed, self.agents, self.profile = seed, {}, {}
        self.market = True  # False: the reserve sells only through each country's share
        for strategy, profile, activity in plan:
            self.join(strategy, profile, activity)

    def join(self, strategy, profile, activity=1.0) -> str:
        slot = len(self.agents)
        rng = random.Random(f"{self.seed}:{slot}")
        cid = f"n{slot:02d}"
        quality, position = location(rng, profile), rng.randrange(19)
        self.w.activate(slot, cid, quality, position)
        self.agents[cid] = Agent(cid, strategy, self.seed, activity)
        self.profile[cid] = profile
        return cid

    def run(self, days: int) -> None:
        w = self.w
        for _ in range(days * 2):
            if w.minute % DAY == 0 and self.market:
                self._reserve_offers()
            ids = list(self.agents)
            random.Random(f"{self.seed}:{w.minute}").shuffle(ids)  # nobody is always first in the queue
            for cid in ids:
                self.agents[cid].act(w)
            w.run_until(w.minute + 12 * HOUR)
        w.check()

    def _reserve_offers(self) -> None:
        w = self.w
        for res in w.rules.starter_goods:
            qty = w.goods.have("reserve", res) // 5
            if qty:
                price = w.catalog.resources[res].price * w.rules.reserve_markup // PPM
                try:
                    w.reserve_sell(res, price, qty)
                except RuleError:
                    continue
