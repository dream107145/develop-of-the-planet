"""The planet: genesis, charter activation, commands and the ordered clock."""

import hashlib
import json
from dataclasses import asdict
from itertools import combinations

from . import agents, autopilot, construction, contracts, layout, market, review, season, towns
from .catalog import Catalog
from .economy import advance
from .errors import RuleError
from .ledger import Goods, Ledger
from .rules import DAY, HOUR, LOT, PPM, C, Rules
from .state import Contract, Country, Order, Project, Review, Shipment

KEEP_TRADES = 30 * DAY  # older trades stay in the database only, so that a planet stays quick to load
KEEP_COMMANDS = 2000
MARKET_COMMANDS = ("order", "cancel_order", "purchase", "contract_offer", "contract_accept")

PLAIN = "slots minute last_id claimed done stats trades trade_count command_count loss_ppm".split() + [
    "deals",
    "deal_count",
]


class World:
    def __init__(self, rules: Rules, catalog: Catalog, slots: int, seed: int = 0, journal: bool = False):
        self.rules, self.catalog, self.seed, self.slots = rules, catalog, seed, slots
        self.minute = 0
        self.last_id = 0
        self.countries: dict[str, Country] = {}
        self.claimed: dict[str, str] = {}  # slot -> country
        self.orders: list[Order] = []
        self.shipments: list[Shipment] = []
        self.contracts: list[Contract] = []
        self.done: dict[str, object] = {}  # idempotency key -> result
        self.stats: dict[str, int] = {}
        self.trades: list[list] = []  # the last 30 days
        self.deals: list[list] = []  # between two players, in the last days; see review.py
        self.reviews: list[Review] = []
        self.deal_count = 0
        self.trade_count = self.command_count = 0  # ever
        self.loss_ppm = 0
        self.reserve_handling = 10_000 * LOT
        # Food, delivered utilities, rent and public payroll of the doc 15 starter day.
        self.baseline_gdp = 3_570_000 * C
        self.ledger, self.goods = Ledger(journal), Goods()
        charter = sum(rules.endowment.values())
        accounts = {f"charter:{s}": charter for s in range(slots)}
        accounts["reserve"] = charter * slots * rules.reserve_share // PPM
        self.ledger.genesis(accounts)
        for s in range(slots):
            for res, qty in rules.starter_goods.items():
                self.goods.add(f"charter:{s}", res, qty, "genesis")
        for res, qty in rules.starter_goods.items():
            self.goods.add("reserve", res, qty * slots * rules.reserve_goods_share // PPM, "genesis")

    def next_id(self) -> int:
        self.last_id += 1
        return self.last_id

    def deposit_size(self, dep: str) -> int:
        """Enough for five basic extractors over 30 days (doc 15 section 4 sets the 30-day minimum)."""
        rate = max(b.deposits.get(dep, 0) for b in self.catalog.buildings.values())
        return rate * 5 * 30

    def deal_deposits(self, slot: int) -> tuple[str, ...]:
        """The deposit types at a slot: every combination appears equally often across the planet."""
        kinds = sorted({d for b in self.catalog.buildings.values() for d in b.deposits})
        hands = list(combinations(kinds, self.rules.deposit_types))
        return hands[(slot + slot // len(hands) + self.seed) % len(hands)]

    def activate(
        self,
        slot: int,
        cid: str,
        quality: dict[str, int] | None = None,
        position: int = 0,
        deposits: tuple[str, ...] | None = None,
    ) -> Country:
        """Release one charter's locked money and goods. A slot can never be released twice."""
        if self.minute % HOUR:
            raise RuleError("CONFLICT", "activation happens on the hour")
        if not 0 <= slot < self.slots or str(slot) in self.claimed:
            raise RuleError("CHARTER_UNAVAILABLE", str(slot))
        if cid in self.countries or cid == market.RESERVE or ":" in cid:
            raise RuleError("DUPLICATE_CHARTER", cid)
        if deposits is None:
            deposits = self.deal_deposits(slot)
        r, source = self.rules, f"charter:{slot}"
        c = Country(
            id=cid,
            slot=slot,
            minute=self.minute,
            activated=self.minute,
            position=position,
            population=r.population,
            income_tax=r.income_tax,
            bld={b: [n, 0, 0] for b, n in r.starter_buildings.items()},
            starter=dict(r.starter_buildings),
            quality=dict(quality or {}),
            deposits={
                d: self.deposit_size(d)
                for b in self.catalog.buildings.values()
                for d in b.deposits
                if d in deposits
            },
            prices={k: v.price for k, v in self.catalog.resources.items()},
        )
        self.ledger.post(
            "activation",
            {source: -sum(r.endowment.values()), **{c.acct(a): v for a, v in r.endowment.items()}},
        )
        for res, qty in r.starter_goods.items():
            self.goods.move(source, c.acct("firm"), res, qty)
        layout.fill(self, c)
        self.claimed[str(slot)] = cid
        self.countries[cid] = c
        return c

    # --- commands

    def submit(self, key: str, cid: str, command: str, now: int | None = None, **args):
        """Apply a command once. Repeating a key returns the first result with no second effect."""
        full_key = f"{cid}/{key}"
        if full_key in self.done:
            return self.done[full_key]
        if self.minute % HOUR:
            raise RuleError("CONFLICT", "commands are applied on the hour in Stage 0")
        if command in MARKET_COMMANDS and now is not None and now - self.minute > self.rules.stale_minutes:
            raise RuleError("MARKET_PAUSED", "simulation is catching up")
        c = self.countries.get(cid)
        if c is None:
            raise RuleError("FORBIDDEN", cid)
        match command:
            case "build":
                result = construction.start(self, c, args["type"], -1, args.get("plot"))
            case "upgrade":
                result = construction.start(self, c, args["type"], args["level"], args.get("plot"))
            case "found_town":
                result = towns.found(self, c, **args)
            case "cancel_project":
                result = construction.cancel(self, c, args["project"])
            case "order":
                result = market.place(self, cid, **args)
            case "cancel_order":
                result = market.cancel_order(self, cid, args["order"])
            case "income_tax":
                if not 0 <= args["rate"] <= self.rules.income_tax_max:
                    raise RuleError("OVER_CAP", "income tax")
                c.tax_next = -1 if args["rate"] == c.income_tax else args["rate"]
                result = None
            case "purchase":
                result = market.buy_from_reserve(self, c, **args)
            case "autopilot":
                result = autopilot.save(self, c, **args)
            case "contract_offer":
                result = contracts.offer(self, cid, **args)
            case "contract_accept":
                result = contracts.accept(self, cid, args["contract"], args.get("actor", "firm"))
            case "contract_end":
                result = contracts.end(self, cid, args["contract"])
            case "staffing":
                self.catalog.building(args["type"])
                if not 0 <= args["target"] <= PPM:
                    raise RuleError("OVER_CAP", "staffing target")
                c.target[args["type"]] = args["target"]
                c.autopilot.get("paused", {}).pop(args["type"], None)  # the president decides
                result = None
            case _:
                raise RuleError("RULE_FORBIDDEN", command)
        self.done[full_key] = result
        self.command_count += 1
        if len(self.done) > KEEP_COMMANDS:
            del self.done[next(iter(self.done))]
        return result

    # --- clock

    def run_until(self, target: int) -> None:
        """Process every interval up to target in order: arrivals, then production, hour by hour."""
        if target < self.minute or target % 5:
            raise RuleError("CONFLICT", "bad target time")
        while self.minute < target:
            stop = min(target, (self.minute // HOUR + 1) * HOUR)
            due = sorted((s for s in self.shipments if s.arrive <= stop), key=lambda s: (s.arrive, s.id))
            for s in due:
                for cid in (s.seller, s.buyer):
                    if cid in self.countries:
                        advance(self, self.countries[cid], s.arrive)
                self.minute = s.arrive
                market.deliver(self, s)
                self.shipments.remove(s)
            for c in self.countries.values():
                advance(self, c, stop)
            self.minute = stop
            if stop % HOUR == 0:
                market.expire_orders(self)
            if stop % DAY == 0:
                self.reserve_handling = 10_000 * LOT
                self.trades = [t for t in self.trades if t[0] >= stop - KEEP_TRADES]
                review.look(self)
                if stop // DAY % self.rules.season_days == 0:
                    season.close(self)
            if stop % HOUR == 0:
                contracts.deliver_due(self)
                market.rematch(self)
                autopilot.run(self)
                agents.run(self)

    # --- audit and snapshots

    def check(self) -> None:
        self.ledger.check()
        self.goods.check()
        escrow = sum(o.escrow for o in self.orders)
        cargo = sum(s.value + s.fee + s.freight for s in self.shipments)
        if self.ledger["market"] != escrow or self.ledger["shipments"] != cargo:
            raise RuleError("ESCROW_MISMATCH")
        if self.ledger[contracts.ACCOUNT] != contracts.held(self):
            raise RuleError("ESCROW_MISMATCH", "contracts")
        for c in self.countries.values():
            held = sum(p.cost - p.paid_home - p.paid_firm for p in c.projects)
            if self.ledger[c.acct("projects")] != held or c.debt < 0:
                raise RuleError("ESCROW_MISMATCH", c.id)
            if c.incoming != sum(o.left for o in self.orders if o.cid == c.id and o.side == "buy") + sum(
                s.qty for s in self.shipments if s.buyer == c.id
            ):
                raise RuleError("INCOMING_MISMATCH", c.id)
            layout.audit(self, c)

    def to_state(self) -> dict:
        return {
            **{k: getattr(self, k) for k in ("seed", *PLAIN)},
            "reserve_handling": self.reserve_handling,
            "rules": self.rules.hash,
            "countries": {k: asdict(c) for k, c in self.countries.items()},
            "orders": [asdict(o) for o in self.orders],
            "shipments": [asdict(s) for s in self.shipments],
            "contracts": [asdict(k) for k in self.contracts],
            "reviews": [asdict(x) for x in self.reviews],
            "balances": self.ledger.balances,
            "genesis_total": self.ledger.genesis_total,
            "goods": self.goods.to_state(),
        }

    def dumps(self) -> str:
        return json.dumps(self.to_state(), sort_keys=True)

    @property
    def state_hash(self) -> str:
        return hashlib.sha256(self.dumps().encode()).hexdigest()

    @classmethod
    def loads(cls, text: str, rules: Rules, catalog: Catalog) -> "World":
        return cls.from_state(json.loads(text), rules, catalog)

    @classmethod
    def from_state(cls, data: dict, rules: Rules, catalog: Catalog, journal: bool = False) -> "World":
        """Rebuild a world from `to_state` data, which it takes over."""
        if data["rules"] != rules.hash:
            raise RuleError("CONFLICT", "snapshot was made with different rules")
        w = cls(rules, catalog, 0, data["seed"], journal)
        for k in PLAIN:
            setattr(w, k, data[k])
        w.reserve_handling = data["reserve_handling"]
        if journal:
            w.ledger.journal = []  # the entry for the empty genesis above
        w.ledger.balances, w.ledger.genesis_total = data["balances"], data["genesis_total"]
        for k, v in data["goods"].items():
            getattr(w.goods, k).clear()
            getattr(w.goods, k).update(v)
        w.orders = [Order(**o) for o in data["orders"]]
        w.shipments = [Shipment(**s) for s in data["shipments"]]
        w.contracts = [Contract(**k) for k in data["contracts"]]
        w.reviews = [Review(**x) for x in data["reviews"]]
        # Key order is part of processing order, so restore countries by activation, not by JSON sort order.
        by_age = sorted(data["countries"].values(), key=lambda c: (c["activated"], c["slot"]))
        for c in by_age:
            c["projects"] = [Project(**p) for p in c["projects"]]
            w.countries[c["id"]] = country = Country(**c)
            if not country.plots:
                layout.fill(w, country)
        return w
