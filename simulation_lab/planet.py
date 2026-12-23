"""Seeded planets with three location profiles, and the loop that runs agents against the engine."""

import random

from app.content import load_catalog
from app.domain.agents import Agent
from app.domain.geography import location
from app.domain.rules import HOUR, Rules
from app.domain.world import World


class Planet:
    def __init__(self, seed, plan, slots=None, rules=None):
        """plan: list of (strategy, profile, activity)."""
        self.w = World(rules or Rules(), load_catalog(), slots or len(plan), seed)
        self.seed, self.agents, self.profile = seed, {}, {}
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
            ids = list(self.agents)
            random.Random(f"{self.seed}:{w.minute}").shuffle(ids)  # nobody is always first in the queue
            for cid in ids:
                self.agents[cid].act(w)
            w.run_until(w.minute + 12 * HOUR)
        w.check()
