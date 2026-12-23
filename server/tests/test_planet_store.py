import asyncio
import os
import random
import subprocess
import sys
import time
from pathlib import Path

import asyncpg
import pytest
from app.content import load_catalog
from app.domain.errors import RuleError
from app.domain.rules import HOUR, LOT, PPM, C, Rules
from app.migrate import migrate, read_migrations
from app.repositories.planet_store import PlanetStore, SaveConflict

from simulation_lab.experiments import plan
from simulation_lab.planet import Planet

CATALOG = load_catalog()


@pytest.fixture
def db(database_url):
    """Run a test's coroutine with a migrated database."""

    def run(work):
        async def go():
            conn = await asyncpg.connect(database_url)
            try:
                await migrate(conn, read_migrations())
                return await work(conn)
            finally:
                await conn.close()

        return asyncio.run(go())

    run.url = database_url
    return run


async def busy_planet(conn, countries=3) -> PlanetStore:
    """Building, trade, lost cargo and public credit, all under way."""
    store = await PlanetStore.create(conn, Rules(), CATALOG, slots=4, seed=7)
    w = store.world
    w.loss_ppm = PPM // 5
    for i in reversed(range(countries)):  # claimed out of slot order
        w.activate(i, f"c{i}", {"farm": 1100}, position=i * 4)
    order = dict(actor="firm", res="food", price=170_000, hours=30)
    for n in range(12):
        w.submit(f"s{n}", "c0", "order", side="sell", qty=9 * LOT + n, **order)
        w.submit(f"b{n}", "c1", "order", side="buy", qty=5 * LOT, max_total=1_000_000, **order)
    credit = order | dict(actor="gov", side="buy", qty=20 * LOT, max_total=4_000_000, credit=True)
    w.submit("credit", "c2", "order", **credit)
    w.submit("farm", "c0", "build", type="farm")
    w.submit("clinic", "c1", "build", type="clinic")
    w.submit("staff", "c2", "staffing", type="farm", target=400_000)
    await store.save(conn)
    return store


async def assert_sound(conn) -> None:
    """The books still match, judged by the database alone."""
    assert await conn.fetch("SELECT * FROM account_mismatches") == []
    assert await conn.fetchval("SELECT sum(balance) FROM accounts") == 0
    wrong = await conn.fetch(
        """SELECT resource, sum(qty) FROM (
               SELECT resource, available + reserved + in_transit AS qty FROM inventories
               UNION ALL SELECT resource, CASE kind WHEN 'source' THEN -qty ELSE qty END FROM goods_flows
           ) all_goods GROUP BY resource HAVING sum(qty) <> 0"""
    )
    assert wrong == []


def test_doc15_worked_day_is_exact_through_the_database(db):
    async def work(conn):
        store = await PlanetStore.create(conn, Rules(), CATALOG, slots=1, seed=0)
        store.world.activate(0, "c0")
        await store.save(conn)
        for _ in range(24):
            await store.advance_hour(conn)
            store = await PlanetStore.load(conn, store.id, CATALOG)
        rows = await conn.fetch("SELECT name, balance FROM accounts WHERE name LIKE 'c0:%'")
        now = {r["name"]: r["balance"] for r in rows}
        start = Rules().endowment
        change = {a: now[f"c0:{a}"] - start[a] for a in start}
        assert change == {"home": 4512 * C, "firm": -5400 * C, "gov": 888 * C}
        assert await conn.fetchval("SELECT count(*) FROM planet_hours") == 24
        taxes = """SELECT sum(p.amount) FROM ledger_postings p
                   JOIN ledger_transactions t ON (t.planet_id, t.id) = (p.planet_id, p.transaction_id)
                   WHERE t.memo = 'income tax' AND p.account = 'c0:gov'"""
        assert await conn.fetchval(taxes) == 432_888 * C
        await assert_sound(conn)

    db(work)


def test_scripted_players_cannot_tell_that_the_world_is_reloaded(db):
    """Twelve days of real play, saved and reloaded every day, against the same play in memory."""

    async def work(conn):
        people, days = plan(6, 3), 12
        alone = Planet(3, people)
        for _ in range(days):
            alone.run(1)

        store = await PlanetStore.create(conn, Rules(), CATALOG, slots=6, seed=3)
        p = Planet(3, [], slots=6)
        p.w = store.world
        for person in people:
            p.join(*person)
        for _ in range(days):
            p.run(1)
            await store.save(conn)
            store = await PlanetStore.load(conn, store.id, CATALOG)
            p.w = store.world
        assert store.world.trades and any(c.stage > 1 for c in store.world.countries.values())
        assert store.world.to_state() == alone.w.to_state()
        await assert_sound(conn)

    db(work)


def test_killing_the_worker_gives_the_same_final_state(db):
    hours = 60

    async def prepare(conn):
        store = await busy_planet(conn)
        assert store.world.shipments and store.world.orders
        copy = await PlanetStore.load(conn, store.id, CATALOG)
        copy.world.run_until(hours * HOUR)
        return str(store.id), copy.world.state_hash

    planet, expected = db(prepare)
    env = os.environ | {"DATABASE_URL": db.url, "PYTHONPATH": str(Path(__file__).parents[1])}
    command = [sys.executable, "-m", "app.workers.simulate", planet, "--until-hour", str(hours)]

    async def minute(conn):
        return await conn.fetchval("SELECT minute FROM planets")

    rng, kills = random.Random(1), 0
    for _ in range(4):
        before = db(minute)
        worker = subprocess.Popen(command, env=env)
        deadline = time.monotonic() + 30
        while db(minute) == before and worker.poll() is None and time.monotonic() < deadline:
            time.sleep(0.01)
        time.sleep(rng.random() * 0.1)
        if worker.poll() is None:
            worker.kill()
            kills += 1
        worker.wait(30)
    assert kills >= 2 and db(minute) < hours * HOUR, "the worker finished before it could be killed"
    subprocess.run(command, env=env, check=True, timeout=120)

    async def compare(conn):
        store = await PlanetStore.load(conn, planet, CATALOG)
        assert store.world.state_hash == expected
        done = await conn.fetch("SELECT minute FROM planet_hours ORDER BY minute")
        assert [r["minute"] for r in done] == [h * HOUR for h in range(1, hours + 1)]
        await assert_sound(conn)

    db(compare)


class Failing:
    """A connection that breaks at the nth statement."""

    def __init__(self, conn, n):
        self.conn, self.left = conn, n

    def __getattr__(self, name):
        real = getattr(self.conn, name)
        if name == "transaction":
            return real

        async def call(*args, **kwargs):
            self.left -= 1
            if self.left < 0:
                raise ConnectionError("broken")
            return await real(*args, **kwargs)

        return call


def test_a_failure_anywhere_in_a_save_leaves_nothing_behind(db):
    async def work(conn):
        planet = (await busy_planet(conn)).id
        before = (await PlanetStore.load(conn, planet, CATALOG)).world.state_hash
        for n in range(100):
            store = await PlanetStore.load(conn, planet, CATALOG)
            try:
                await store.advance_hour(Failing(conn, n))
                break
            except ConnectionError:
                assert (await PlanetStore.load(conn, planet, CATALOG)).world.state_hash == before
        assert n > 10  # it did fail at many different places
        assert store.world.minute == HOUR and store.world.state_hash != before
        assert (await PlanetStore.load(conn, planet, CATALOG)).world.state_hash == store.world.state_hash
        await assert_sound(conn)

    db(work)


def test_two_workers_cannot_process_the_same_hour(db):
    async def work(conn):
        planet = (await busy_planet(conn)).id
        other = await asyncpg.connect(db.url)
        stores = [await PlanetStore.load(conn, planet, CATALOG) for _ in range(2)]
        results = await asyncio.gather(
            stores[0].advance_hour(conn), stores[1].advance_hour(other), return_exceptions=True
        )
        await other.close()
        assert sorted(type(r) for r in results if r) == [SaveConflict]
        assert await conn.fetchval("SELECT count(*) FROM planet_hours") == 1
        await assert_sound(conn)

    db(work)


def test_repeated_command_after_a_reload_has_one_effect(db):
    async def work(conn):
        store = await busy_planet(conn)
        first = store.world.done["c0/farm"]
        store = await PlanetStore.load(conn, store.id, CATALOG)
        before = store.world.state_hash
        assert store.world.submit("farm", "c0", "build", type="farm") == first
        assert store.world.state_hash == before

    db(work)


def test_the_planet_keeps_its_own_rules_and_refuses_another_catalog(db):
    async def work(conn):
        store = await PlanetStore.create(
            conn, Rules(freight=123, stage_demand=(1, 1, 1, 1, 1, 1)), CATALOG, 1, 0
        )
        assert (await PlanetStore.load(conn, store.id, CATALOG)).world.rules == store.world.rules
        smaller = type(CATALOG)(CATALOG.resources, dict(list(CATALOG.buildings.items())[:-1]))
        with pytest.raises(RuleError, match="CONFLICT"):
            await PlanetStore.load(conn, store.id, smaller)
        with pytest.raises(RuleError, match="NOT_FOUND"):
            await PlanetStore.load(conn, "00000000-0000-0000-0000-000000000000", CATALOG)

    db(work)


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE accounts SET balance = -1 WHERE name = 'c0:firm'",
        "UPDATE inventories SET available = -1 WHERE actor = 'c0:firm'",
        "UPDATE countries SET slot = 1 WHERE id = 'c0'",
        "UPDATE ledger_postings SET amount = amount + 1",
        "DELETE FROM ledger_transactions",
        "INSERT INTO planet_hours SELECT planet_id, minute, 0 FROM planet_hours",
        "INSERT INTO ledger_postings SELECT planet_id, max(transaction_id), 'reserve', 5 "
        "FROM ledger_postings GROUP BY planet_id",
    ],
)
def test_the_database_itself_refuses_broken_books(db, sql):
    async def work(conn):
        store = await busy_planet(conn)
        await store.advance_hour(conn)
        with pytest.raises((asyncpg.IntegrityConstraintViolationError, asyncpg.RaiseError)):
            await conn.execute(sql)
        await assert_sound(conn)

    db(work)
