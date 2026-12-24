"""Saves and loads a planet's economy. Each save is one transaction: all of it is stored, or none of it."""

import hashlib
import json
from collections import defaultdict
from dataclasses import asdict, fields
from itertools import islice

from app.domain.catalog import Catalog
from app.domain.errors import RuleError
from app.domain.rules import DAY, HOUR, Rules
from app.domain.state import Contract, Order, Review, Shipment
from app.domain.world import KEEP_COMMANDS, KEEP_TRADES, World

COUNTRY = (
    "slot activated minute position population income_tax tax_next stage streak debt defaults loss_carry "
    "pollution income_factor productivity short_days handled incoming completed upgrades trades receipts "
    "partners contracts_due contracts_met pacts"
).split()
COUNTERS = [
    "carry",
    "hour",
    "day",
    "reserve_bought",
    "plots",
    "towns",
    "events",
    "autopilot",
    "computer",
    "heritage",
]
PROJECT = "type from_level payer cost minutes done material_value paid_home paid_firm".split()
BUILDING = {  # column: field of Country
    "levels": "bld",
    "upgrading": "upgrading",
    "starter": "starter",
    "quality": "quality",
    "target": "target",
    "condition": "condition",
}
ORDER = [f.name for f in fields(Order) if f.name != "id"]
CONTRACT = [f.name for f in fields(Contract) if f.name != "id"]
SHIPMENT = [f.name for f in fields(Shipment) if f.name != "id"]
DEAL = ("seller", "buyer", "res", "qty", "price", "contract")
REVIEW = [f.name for f in fields(Review) if f.name != "id"]
DAY_REPORT = (
    "stage food water power shelter health education employment environment welfare gdp gov firm home debt "
    "defaults profit firm_cost gov_cost receipts debt_service food_days handled plots tax clinics "
    "tech partners contracts score"
).split()

# Tables whose rows change: key columns (after planet_id), then the other columns.
TABLES = {
    "countries": (["id"], COUNTRY + COUNTERS),
    "country_buildings": (["country_id", "type"], list(BUILDING)),
    "country_prices": (["country_id", "resource"], ["price"]),
    "country_deposits": (["country_id", "type"], ["stock"]),
    "accounts": (["name"], ["balance"]),
    "inventories": (["actor", "resource"], ["available", "reserved", "in_transit"]),
    "goods_flows": (["kind", "resource", "reason"], ["qty"]),
    "projects": (["id"], ["country_id", *PROJECT, "materials", "used"]),
    "orders": (["id"], ORDER),
    "shipments": (["id"], SHIPMENT),
    "contracts": (["id"], CONTRACT),
    "reviews": (["id"], REVIEW),
}


class SaveConflict(Exception):
    """Another process has saved this planet since it was loaded. Load it again before continuing."""


def catalog_hash(catalog: Catalog) -> str:
    return hashlib.sha256(json.dumps(asdict(catalog), sort_keys=True).encode()).hexdigest()[:12]


def _dump(value) -> str | None:
    return None if value is None else json.dumps(value, sort_keys=True)


def _load(text: str | None):
    return None if text is None else json.loads(text)


def _whose(table: str, key: tuple, values: tuple) -> tuple:
    """The countries that a table row is about."""
    if table in ("accounts", "inventories"):
        return (key[0].partition(":")[0],)
    if table == "projects":
        return (values[0],)
    if table == "orders":
        return (values[ORDER.index("cid")],)
    if table in ("shipments", "contracts"):
        names = SHIPMENT if table == "shipments" else CONTRACT
        return values[names.index("seller")], values[names.index("buyer")]
    if table == "reviews":
        return values[REVIEW.index("a")], values[REVIEW.index("b")]
    return (key[0],)


def _rows(w: World) -> dict[str, dict[tuple, tuple]]:
    """The planet as table rows: {table: {key: values}}."""
    out: dict[str, dict[tuple, tuple]] = {t: {} for t in TABLES}
    for c in w.countries.values():
        values = [getattr(c, k) for k in COUNTRY]
        out["countries"][(c.id,)] = tuple(tuple(v) if isinstance(v, list) else v for v in values) + tuple(
            _dump(getattr(c, k)) for k in COUNTERS
        )
        tables = [getattr(c, name) for name in BUILDING.values()]
        for bid in set().union(*tables):
            row = (t.get(bid) for t in tables)
            out["country_buildings"][(c.id, bid)] = tuple(tuple(v) if isinstance(v, list) else v for v in row)
        for res, price in c.prices.items():
            out["country_prices"][(c.id, res)] = (price,)
        for kind, stock in c.deposits.items():
            out["country_deposits"][(c.id, kind)] = (stock,)
        for p in c.projects:
            values = (getattr(p, k) for k in PROJECT)
            out["projects"][(p.id,)] = (c.id, *values, _dump(p.materials), _dump(p.used))
    out["accounts"] = {(name,): (v,) for name, v in w.ledger.balances.items()}
    out["accounts"][("genesis",)] = (-w.ledger.genesis_total,)
    goods = w.goods.to_state()
    for actor in goods["stock"] | goods["reserved"]:
        free, held = goods["stock"].get(actor, {}), goods["reserved"].get(actor, {})
        for res in free | held:
            out["inventories"][(actor, res)] = (free.get(res, 0), held.get(res, 0), 0)
    for res, qty in goods["transit"].items():
        out["inventories"][("transit", res)] = (0, 0, qty)
    for kind in ("source", "sink"):
        for res, reasons in goods[f"{kind}s"].items():
            for reason, qty in reasons.items():
                out["goods_flows"][(kind, res, reason)] = (qty,)
    out["orders"] = {(o.id,): tuple(getattr(o, k) for k in ORDER) for o in w.orders}
    out["shipments"] = {(s.id,): tuple(getattr(s, k) for k in SHIPMENT) for s in w.shipments}
    out["contracts"] = {(k.id,): tuple(getattr(k, f) for f in CONTRACT) for k in w.contracts}
    out["reviews"] = {(x.id,): tuple(getattr(x, f) for f in REVIEW) for x in w.reviews}
    return out


class PlanetStore:
    """One planet in memory, together with what the database already holds of it.

    After any error except RuleError, memory may be ahead of the database: drop the store and load again.
    """

    def __init__(self, planet_id, world: World, version: int, saved: dict, next_transaction: int):
        self.id, self.world, self.version = planet_id, world, version
        self._saved, self._next_transaction = saved, next_transaction
        self._minute = world.minute
        self._mark_history()

    def _mark_history(self) -> None:
        w = self.world
        self._trades, self._commands, self._deals = w.trade_count, w.command_count, w.deal_count
        self._days = {c.id: len(c.history) for c in w.countries.values()}

    # --- create and load

    @classmethod
    async def create(cls, conn, rules: Rules, catalog: Catalog, slots: int, seed: int) -> "PlanetStore":
        world = World(rules, catalog, slots, seed, journal=True)
        async with conn.transaction():
            await cls.keep_rules(conn, rules)
            planet_id = await conn.fetchval(
                """INSERT INTO planets (seed, slots, rules_hash, catalog_hash, minute, last_id,
                                        reserve_handling, loss_ppm, stats)
                   VALUES ($1, $2, $3, $4, 0, 0, 0, 0, '{}') RETURNING id""",
                seed,
                slots,
                rules.hash,
                catalog_hash(catalog),
            )
            store = cls(planet_id, world, 0, {t: {} for t in TABLES}, 1)
            await store.save(conn)
        return store

    @staticmethod
    async def keep_rules(conn, rules: Rules) -> None:
        await conn.execute(
            "INSERT INTO rule_sets (hash, version, config) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
            rules.hash,
            rules.version,
            json.dumps(asdict(rules)),
        )

    @classmethod
    async def load(cls, conn, planet_id, catalog: Catalog) -> "PlanetStore":
        """Inside a transaction, the caller must already hold the planet's row lock."""
        if conn.is_in_transaction():
            return await cls._load(conn, planet_id, catalog)
        async with conn.transaction(isolation="repeatable_read", readonly=True):
            return await cls._load(conn, planet_id, catalog)

    @classmethod
    async def _load(cls, conn, planet_id, catalog: Catalog) -> "PlanetStore":
        planet = await conn.fetchrow(
            "SELECT p.*, r.config FROM planets p JOIN rule_sets r ON r.hash = p.rules_hash WHERE p.id = $1",
            planet_id,
        )
        if planet is None:
            raise RuleError("NOT_FOUND", "planet")
        if planet["catalog_hash"] != catalog_hash(catalog):
            raise RuleError("CONFLICT", "planet was made with a different catalog")
        config = json.loads(planet["config"])
        rules = Rules(**{k: tuple(v) if isinstance(v, list) else v for k, v in config.items()})

        async def read(table: str, order: str) -> list:
            # Always in a fixed order: the database may otherwise return rows in any order it likes.
            return await conn.fetch(f"SELECT * FROM {table} WHERE planet_id = $1 ORDER BY {order}", planet_id)

        countries = {}
        for r in await read("countries", "id"):
            row = {k: r[k] for k in COUNTRY} | {k: _load(r[k]) for k in COUNTERS}
            empty = {name: {} for name in (*BUILDING.values(), "prices", "deposits")}
            countries[r["id"]] = {"id": r["id"], **row, **empty, "projects": [], "history": []}
        for r in await read("country_buildings", "country_id, type"):
            for column, name in BUILDING.items():
                if r[column] is not None:
                    countries[r["country_id"]][name][r["type"]] = r[column]
        for r in await read("country_prices", "country_id, resource"):
            countries[r["country_id"]]["prices"][r["resource"]] = r["price"]
        for r in await read("country_deposits", "country_id, type"):
            countries[r["country_id"]]["deposits"][r["type"]] = r["stock"]
        for r in await read("projects", "id"):
            project = {k: r[k] for k in ("id", *PROJECT)}
            project |= {"materials": _load(r["materials"]), "used": _load(r["used"])}
            countries[r["country_id"]]["projects"].append(project)
        for r in await read("country_days", "country_id, day"):
            countries[r["country_id"]]["history"].append({k: r[k] for k in ("day", *DAY_REPORT)})

        goods = {k: defaultdict(dict) for k in ("stock", "reserved", "sources", "sinks")} | {"transit": {}}
        for r in await read("inventories", "actor, resource"):
            if r["in_transit"]:
                goods["transit"][r["resource"]] = r["in_transit"]
            if r["available"]:
                goods["stock"][r["actor"]][r["resource"]] = r["available"]
            if r["reserved"]:
                goods["reserved"][r["actor"]][r["resource"]] = r["reserved"]
        for r in await read("goods_flows", "kind, resource, reason"):
            goods[f"{r['kind']}s"][r["resource"]][r["reason"]] = r["qty"]

        balances = {r["name"]: r["balance"] for r in await read("accounts", "name")}
        genesis_total = -balances.pop("genesis")
        # Only what the world keeps in memory; the rest is history.
        trades = await conn.fetch(
            "SELECT * FROM trades WHERE planet_id = $1 AND minute >= $2 ORDER BY seq",
            planet_id,
            planet["minute"] // DAY * DAY - KEEP_TRADES,
        )
        deals = await conn.fetch(
            "SELECT * FROM deals WHERE planet_id = $1 AND minute >= $2 ORDER BY seq",
            planet_id,
            planet["minute"] // DAY * DAY - rules.review_days * DAY,
        )
        commands = await conn.fetch(
            """SELECT * FROM (SELECT * FROM commands WHERE planet_id = $1 ORDER BY seq DESC LIMIT $2) last
               ORDER BY seq""",
            planet_id,
            KEEP_COMMANDS,
        )
        count = "SELECT coalesce(max(seq) + 1, 0) FROM {} WHERE planet_id = $1"
        plain = ("seed", "slots", "minute", "last_id", "loss_ppm", "reserve_handling")
        state = {
            **{k: planet[k] for k in plain},
            "stats": _load(planet["stats"]),
            "rules": rules.hash,
            "claimed": {str(c["slot"]): cid for cid, c in countries.items()},
            "done": {r["key"]: _load(r["result"]) for r in commands},
            "trade_count": await conn.fetchval(count.format("trades"), planet_id),
            "command_count": await conn.fetchval(count.format("commands"), planet_id),
            "trades": [[r["minute"], r["res"], r["price"], r["qty"]] for r in trades],
            "deals": [[r[k] for k in ("minute", *DEAL)] for r in deals],
            "deal_count": await conn.fetchval(count.format("deals"), planet_id),
            "countries": countries,
            "orders": [{k: r[k] for k in ("id", *ORDER)} for r in await read("orders", "id")],
            "shipments": [{k: r[k] for k in ("id", *SHIPMENT)} for r in await read("shipments", "id")],
            "contracts": [{k: r[k] for k in ("id", *CONTRACT)} for r in await read("contracts", "id")],
            "reviews": [{k: r[k] for k in ("id", *REVIEW)} for r in await read("reviews", "id")],
            "balances": balances,
            "genesis_total": genesis_total,
            "goods": goods,
        }
        if rules.hash != planet["rules_hash"]:
            raise RuleError("CONFLICT", "stored rules do not match their hash")
        world = World.from_state(state, rules, catalog, journal=True)
        world.check()
        last = await conn.fetchval(
            "SELECT coalesce(max(id), 0) FROM ledger_transactions WHERE planet_id = $1", planet_id
        )
        return cls(planet_id, world, planet["version"], _rows(world), last + 1)

    # --- save

    async def advance_hour(self, conn) -> None:
        """Simulate up to the next full hour and save it."""
        self.world.run_until((self.world.minute // HOUR + 1) * HOUR)
        await self.save(conn, hour=True)

    async def save(self, conn, hour: bool = False) -> None:
        """Store what changed since the last save. Raises SaveConflict if someone else saved first."""
        w = self.world
        w.check()
        rows = _rows(w)
        async with conn.transaction():
            # This update also locks the planet, so savers take turns.
            updated = await conn.execute(
                """UPDATE planets SET version = version + 1, minute = $3, last_id = $4, reserve_handling = $5,
                                      loss_ppm = $6, stats = $7
                   WHERE id = $1 AND version = $2""",
                self.id,
                self.version,
                w.minute,
                w.last_id,
                w.reserve_handling,
                w.loss_ppm,
                _dump(w.stats),
            )
            if updated != "UPDATE 1":
                raise SaveConflict(str(self.id))
            if hour:
                await conn.execute(
                    "INSERT INTO planet_hours (planet_id, minute, version) VALUES ($1, $2, $3)",
                    self.id,
                    w.minute,
                    self.version + 1,
                )
            for table in TABLES:
                await self._write_changes(conn, table, rows[table])
            next_transaction = await self._append_ledger(conn)
            await self._append_history(conn)
            news = json.dumps({"planet": str(self.id), **self._news(rows)})
            await conn.execute("SELECT pg_notify('planet_changes', $1)", news)  # sent on commit
        self.version += 1
        self._saved, self._next_transaction = rows, next_transaction
        self._minute = w.minute
        w.ledger.journal.clear()
        self._mark_history()

    def _news(self, rows: dict) -> dict:
        """Whom this save concerns, so that the other players need not read everything again."""
        before = self._saved
        everyone = self.world.minute != self._minute or rows["countries"].keys() != before["countries"].keys()
        about: set[str] = set()
        if not everyone:
            for table in TABLES:
                if table != "goods_flows":
                    for key, values in before[table].items() ^ rows[table].items():
                        about.update(_whose(table, key, values))
            about &= {cid for (cid,) in rows["countries"]}
        if everyone or not about or len(about) > 100:
            return {"everyone": True}
        return {"countries": sorted(about), "market": before["orders"] != rows["orders"]}

    async def _write_changes(self, conn, table: str, now: dict[tuple, tuple]) -> None:
        keys, values = TABLES[table]
        before = self._saved[table]
        gone = [(self.id, *k) for k in before if k not in now]
        if gone:
            match = " AND ".join(f"{k} = ${i}" for i, k in enumerate(keys, 2))
            await conn.executemany(f"DELETE FROM {table} WHERE planet_id = $1 AND {match}", gone)
        changed = [(self.id, *k, *v) for k, v in now.items() if before.get(k) != v]
        if changed:
            names = [f'"{c}"' for c in (*keys, *values)]
            marks = ", ".join(f"${i}" for i in range(1, len(names) + 2))
            updates = ", ".join(f'"{v}" = excluded."{v}"' for v in values)
            await conn.executemany(
                f"""INSERT INTO {table} (planet_id, {", ".join(names)}) VALUES ({marks})
                    ON CONFLICT (planet_id, {", ".join(keys)}) DO UPDATE SET {updates}""",
                changed,
            )

    async def _append_ledger(self, conn) -> int:
        totals: dict[str, dict[str, int]] = {}
        for memo, postings in self.world.ledger.journal:
            if memo == "genesis":
                postings = {**postings, "genesis": -sum(postings.values())}
            total = totals.setdefault(memo, defaultdict(int))
            for account, amount in postings.items():
                total[account] += amount
        transactions, lines, number = [], [], self._next_transaction
        for memo, total in totals.items():
            entries = [(self.id, number, a, amount) for a, amount in total.items() if amount]
            if entries:
                transactions.append((self.id, number, self.world.minute, memo))
                lines += entries
                number += 1
        # One COPY per table: the balance trigger checks all the postings of a transaction together.
        await conn.copy_records_to_table("ledger_transactions", records=transactions)
        await conn.copy_records_to_table("ledger_postings", records=lines)
        return number

    async def _append_history(self, conn) -> None:
        w = self.world
        new = len(w.trades) - (w.trade_count - self._trades)
        trades = [(self.id, n, *t) for n, t in enumerate(w.trades[new:], self._trades)]
        new = len(w.deals) - (w.deal_count - self._deals)
        deals = [(self.id, n, *d) for n, d in enumerate(w.deals[new:], self._deals)]
        new = len(w.done) - (w.command_count - self._commands)
        commands = [
            (self.id, key, n, _dump(result))
            for n, (key, result) in enumerate(islice(w.done.items(), new, None), self._commands)
        ]
        days = [
            (self.id, c.id, d["day"], *(d[k] for k in DAY_REPORT))
            for c in w.countries.values()
            for d in c.history[self._days.get(c.id, 0) :]
        ]
        if trades:
            await conn.copy_records_to_table("trades", records=trades)
        if deals:
            await conn.copy_records_to_table("deals", records=deals)
        if commands:
            await conn.copy_records_to_table(
                "commands", records=commands, columns=["planet_id", "key", "seq", "result"]
            )
        if days:
            columns = ["planet_id", "country_id", "day", *DAY_REPORT]
            await conn.copy_records_to_table("country_days", records=days, columns=columns)
