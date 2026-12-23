"""Cash and goods ledgers. Every change is balanced; nothing goes negative."""

from collections import defaultdict

from .errors import RuleError


class Ledger:
    """Integer minor-unit cash accounts. Money only enters through `genesis`, once."""

    def __init__(self, journal: bool = False):
        self.balances: dict[str, int] = {}
        self.genesis_total = 0
        self.journal: list[tuple[str, dict[str, int]]] | None = [] if journal else None

    def genesis(self, allocations: dict[str, int]) -> None:
        if self.balances:
            raise RuleError("GENESIS_DONE")
        if any(v < 0 for v in allocations.values()):
            raise RuleError("INVALID_UNIT", "negative genesis")
        self.balances = dict(allocations)
        self.genesis_total = sum(allocations.values())
        if self.journal is not None:
            self.journal.append(("genesis", dict(allocations)))

    def __getitem__(self, account: str) -> int:
        return self.balances.get(account, 0)

    def post(self, memo: str, postings: dict[str, int]) -> None:
        """Apply several signed changes at once; they must sum to zero."""
        if sum(postings.values()) != 0:
            raise RuleError("UNBALANCED", memo)
        for account, delta in postings.items():
            if self[account] + delta < 0:
                raise RuleError("INSUFFICIENT_FUNDS", f"{memo}: {account}")
        for account, delta in postings.items():
            self.balances[account] = self[account] + delta
        if self.journal is not None:
            self.journal.append((memo, dict(postings)))

    def move(self, memo: str, src: str, dst: str, amount: int) -> None:
        if amount < 0:
            raise RuleError("INVALID_UNIT", f"{memo}: negative amount")
        if amount and src != dst:
            self.post(memo, {src: -amount, dst: amount})

    def check(self) -> None:
        if sum(self.balances.values()) != self.genesis_total:
            raise RuleError("MONEY_NOT_CONSERVED")
        if any(v < 0 for v in self.balances.values()):
            raise RuleError("NEGATIVE_CASH")


class Goods:
    """Integer milli-lot stocks: available, reserved and in transit, with every source and sink recorded."""

    def __init__(self):
        self.stock: dict[str, dict[str, int]] = defaultdict(dict)
        self.reserved: dict[str, dict[str, int]] = defaultdict(dict)
        self.transit: dict[str, int] = {}
        self.sources: dict[str, dict[str, int]] = defaultdict(dict)
        self.sinks: dict[str, dict[str, int]] = defaultdict(dict)

    @staticmethod
    def _add(table: dict[str, int], key: str, delta: int, code: str = "INSUFFICIENT_STOCK") -> None:
        value = table.get(key, 0) + delta
        if value < 0:
            raise RuleError(code, key)
        table[key] = value

    @staticmethod
    def _positive(qty: int) -> None:
        if qty < 0:
            raise RuleError("INVALID_UNIT", "negative quantity")

    def have(self, actor: str, res: str) -> int:
        return self.stock[actor].get(res, 0)

    def total(self, actor: str) -> int:
        """Physical space used, including reserved goods."""
        return sum(self.stock[actor].values()) + sum(self.reserved[actor].values())

    def add(self, actor: str, res: str, qty: int, reason: str) -> None:
        self._positive(qty)
        self._add(self.stock[actor], res, qty)
        self._add(self.sources[res], reason, qty)

    def remove(self, actor: str, res: str, qty: int, reason: str, reserved: bool = False) -> None:
        self._positive(qty)
        self._add((self.reserved if reserved else self.stock)[actor], res, -qty)
        self._add(self.sinks[res], reason, qty)

    def move(self, src: str, dst: str, res: str, qty: int) -> None:
        self._positive(qty)
        self._add(self.stock[src], res, -qty)
        self._add(self.stock[dst], res, qty)

    def reserve(self, actor: str, res: str, qty: int) -> None:
        self._positive(qty)
        self._add(self.stock[actor], res, -qty)
        self._add(self.reserved[actor], res, qty)

    def release(self, actor: str, res: str, qty: int) -> None:
        self._positive(qty)
        self._add(self.reserved[actor], res, -qty)
        self._add(self.stock[actor], res, qty)

    def ship(self, actor: str, res: str, qty: int) -> None:
        self._positive(qty)
        self._add(self.reserved[actor], res, -qty)
        self._add(self.transit, res, qty)

    def land(self, actor: str, res: str, qty: int) -> None:
        self._positive(qty)
        self._add(self.transit, res, -qty)
        self._add(self.stock[actor], res, qty)

    def lose(self, res: str, qty: int) -> None:
        self._positive(qty)
        self._add(self.transit, res, -qty)
        self._add(self.sinks[res], "lost", qty)

    def to_state(self) -> dict:
        """Every table without zero entries, so equal stocks always look the same."""

        def filled(table: dict[str, int]) -> dict[str, int]:
            return {k: v for k, v in table.items() if v}

        nested = {
            name: {k: filled(t) for k, t in getattr(self, name).items() if any(t.values())}
            for name in ("stock", "reserved", "sources", "sinks")
        }
        return {**nested, "transit": filled(self.transit)}

    def check(self) -> None:
        held: dict[str, int] = defaultdict(int)
        for table in (*self.stock.values(), *self.reserved.values(), self.transit):
            for res, qty in table.items():
                if qty < 0:
                    raise RuleError("NEGATIVE_STOCK", res)
                held[res] += qty
        for res in {*held, *self.sources, *self.sinks}:
            if held[res] != sum(self.sources[res].values()) - sum(self.sinks[res].values()):
                raise RuleError("GOODS_NOT_CONSERVED", res)
