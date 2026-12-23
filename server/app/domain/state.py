"""Plain, serializable simulation state."""

from dataclasses import dataclass, field

from .rules import PPM

KEEP_EVENTS = 60


@dataclass
class Project:
    id: int
    type: str
    from_level: int  # -1 for a new building, otherwise the level being upgraded
    payer: str
    cost: int
    minutes: int
    materials: dict[str, int]
    material_value: int
    done: int = 0
    used: dict[str, int] = field(default_factory=dict)
    paid_home: int = 0
    paid_firm: int = 0


@dataclass
class Order:
    id: int
    cid: str
    actor: str  # "firm" or "gov"
    res: str
    side: str
    price: int
    qty: int
    left: int
    escrow: int
    expires: int
    credit: bool = False
    essential: bool = False


@dataclass
class Shipment:
    id: int
    arrive: int
    seller: str
    buyer: str
    actor: str
    res: str
    qty: int
    value: int
    fee: int
    freight: int
    credit: bool
    essential: bool
    deadline: int


@dataclass
class Country:
    id: str
    slot: int
    minute: int
    position: int
    population: int
    income_tax: int  # today's rate
    bld: dict[str, list[int]]
    starter: dict[str, int]
    quality: dict[str, int]  # per mille, by building type
    deposits: dict[str, int]
    prices: dict[str, int]
    activated: int = 0
    tax_next: int = -1  # the rate from the next day, or -1 for no change
    reserve_bought: dict[str, int] = field(default_factory=dict)  # from this country's share, ever
    upgrading: dict[str, list[int]] = field(default_factory=dict)
    target: dict[str, int] = field(default_factory=dict)  # staffing target, ppm
    condition: dict[str, int] = field(default_factory=dict)
    carry: dict[str, int] = field(default_factory=dict)
    hour: dict | None = None
    day: dict[str, int] = field(default_factory=dict)
    projects: list[Project] = field(default_factory=list)
    plots: dict[str, list] = field(default_factory=dict)  # see layout.py
    stage: int = 1
    streak: int = 0
    debt: int = 0
    defaults: int = 0
    loss_carry: int = 0
    pollution: int = 0
    income_factor: int = PPM
    productivity: int = PPM
    short_days: int = 0
    handled: int = 0
    incoming: int = 0
    receipts: list[int] = field(default_factory=list)
    completed: int = 0
    upgrades: int = 0
    trades: int = 0
    partners: list[str] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)  # the latest news for the president, oldest first

    def acct(self, actor: str) -> str:
        return f"{self.id}:{actor}"

    def count(self, bid: str) -> int:
        return sum(self.bld.get(bid, ()))

    def note(self, minute: int, kind: str, qty: int = 0, money: int = 0, **about) -> None:
        """Remember an event. Several alike within an hour become one."""
        same = {"hour": -(-minute // 60), "kind": kind, **about}
        for e in reversed(self.events):
            if e["hour"] != same["hour"]:
                break
            if {k: v for k, v in e.items() if k not in ("qty", "money")} == same:
                e["qty"] += qty
                e["money"] += money
                return
        self.events.append(same | {"qty": qty, "money": money})
        del self.events[:-KEEP_EVENTS]

    def tally(self, key: str, amount: int) -> None:
        self.day[key] = self.day.get(key, 0) + amount
