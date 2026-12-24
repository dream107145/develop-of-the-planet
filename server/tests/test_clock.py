import asyncio
import time
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
from app.api import events
from app.content import load_catalog
from app.domain.rules import HOUR
from app.repositories.planet_store import PlanetStore
from app.services.planet_time import set_speed
from app.workers import clock
from starlette.websockets import WebSocketDisconnect
from test_claims import claim, sound


@pytest.fixture
def world(api, make_planet, make_players):
    planet, players = make_planet(3), make_players(3)
    for n in range(2):
        assert claim(api, planet, n, players[n], country_name=f"Land {n}").status_code == 201
    api.planet, api.players = planet, players
    return api


def hours(api):
    return [
        r["minute"] // HOUR for r in api.sql("SELECT minute FROM planet_hours ORDER BY processed_at, minute")
    ]


async def connect(api):
    return await asyncpg.connect(api.database_url)


def test_missed_hours_are_processed_once_and_in_order(world):
    async def go():
        conn = await connect(world)
        expected = await PlanetStore.load(conn, world.planet, load_catalog())
        expected.world.run_until(50 * HOUR)
        start = await conn.fetchval("SELECT started_at FROM planets")
        now, c = start + timedelta(hours=50, minutes=59), clock.Clock()
        counts = [await c.run_due(conn, now) for _ in range(4)]
        again = await PlanetStore.load(conn, world.planet, load_catalog())
        assert again.world.state_hash == expected.world.state_hash
        await conn.close()
        return counts

    assert asyncio.run(go()) == [24, 24, 2, 0]
    assert hours(world) == list(range(1, 51))
    sound(world)


def test_nothing_happens_before_a_full_hour(world):
    async def go():
        conn = await connect(world)
        start = await conn.fetchval("SELECT started_at FROM planets")
        c = clock.Clock()
        result = [await c.run_due(conn, start + timedelta(minutes=m)) for m in (0, 59, 60, 119, 120)]
        await conn.close()
        return result

    assert asyncio.run(go()) == [0, 0, 1, 0, 1]


def test_a_fast_planet_makes_an_hour_a_minute_and_skips_the_pause_before(world):
    async def go():
        conn = await connect(world)
        begin, c = await conn.fetchval("SELECT started_at FROM planets"), clock.Clock()
        assert await c.run_due(conn, begin + timedelta(hours=2)) == 2
        await conn.execute("UPDATE planets SET started_at = started_at - interval '9 hours'")  # a long break
        assert await set_speed(conn, 60) == ["Nova Terra"]
        now = datetime.now(UTC)
        counts = [await c.run_due(conn, now + timedelta(seconds=s)) for s in (0, 55, 62, 62, 302)]
        await conn.close()
        return counts

    assert asyncio.run(go()) == [0, 0, 1, 0, 4]
    assert hours(world) == list(range(1, 8))
    country = world.get("me/countries", headers=world.players[0]).json()["countries"][0]["id"]
    planet = world.get(f"countries/{country}/dashboard", headers=world.players[0]).json()["planet"]
    assert planet["speed"] == 60
    begins, ends = (datetime.fromisoformat(planet[k]) for k in ("as_of", "next_update"))
    assert ends - begins == timedelta(minutes=1)
    sound(world)


def test_two_clocks_and_a_claim_take_turns(world, caplog):
    """While two clocks race through the same hours, a third player claims a country."""

    async def drive():
        conn = await connect(world)
        start, c = await conn.fetchval("SELECT started_at FROM planets"), clock.Clock()
        for h in range(1, 41):
            await c.run_due(conn, start + timedelta(hours=h))
            await asyncio.sleep(0)
        await conn.close()

    async def go():
        joining = asyncio.to_thread(claim, world, world.planet, 2, world.players[2], country_name="Late Land")
        return (await asyncio.gather(drive(), drive(), joining))[2]

    assert asyncio.run(go()).status_code == 201
    assert hours(world) == list(range(1, 41))
    assert not [r for r in caplog.records if r.levelname == "ERROR"]  # turns, not collisions and retries
    late = world.sql("SELECT activated, minute FROM countries WHERE id = 'c002'")[0]
    assert late["activated"] % HOUR == 0 and late["minute"] == 40 * HOUR
    sound(world)


def test_the_clock_survives_losing_the_database(world, monkeypatch):
    monkeypatch.setattr(clock, "CHECK_EVERY", 0.05)
    world.sql("UPDATE planets SET started_at = now() - interval '1 hour'")

    async def go():
        conn = await connect(world)
        task = asyncio.create_task(clock.run(world.database_url))

        async def until(count):
            for _ in range(400):
                if await conn.fetchval("SELECT count(*) FROM planet_hours") == count:
                    return
                await asyncio.sleep(0.02)
            raise AssertionError(f"never reached {count} hours")

        await until(1)
        await conn.execute(
            """SELECT pg_terminate_backend(pid) FROM pg_stat_activity
               WHERE datname = current_database() AND pid <> pg_backend_pid()"""
        )
        await conn.execute("UPDATE planets SET started_at = now() - interval '3 hours'")
        await until(3)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await conn.close()

    asyncio.run(go())
    assert hours(world) == [1, 2, 3]


def test_no_error_stops_the_clock_or_the_listener(world, monkeypatch):
    """asyncpg sometimes reports a lost connection as InternalClientError, which once ended the clock."""
    real, calls = clock.Clock.run_due, []

    async def broken_at_first(self, conn, now):
        calls.append(1)
        if len(calls) < 3:
            raise asyncpg.InternalClientError("cannot switch to state 12")
        return await real(self, conn, now)

    async def broken_listener(self):
        calls.append("listen")
        raise asyncpg.InternalClientError("cannot switch to state 12")

    async def no_wait(_seconds):
        await real_sleep(0.01)

    real_sleep = asyncio.sleep
    monkeypatch.setattr(clock.Clock, "run_due", broken_at_first)
    monkeypatch.setattr(events.Hub, "_listen", broken_listener)
    world.sql("UPDATE planets SET started_at = now() - interval '2 hours'")

    async def go():
        monkeypatch.setattr(asyncio, "sleep", no_wait)
        tasks = [
            asyncio.create_task(clock.run(world.database_url)),
            asyncio.create_task(events.Hub(world.database_url).run()),
        ]
        conn = await connect(world)
        for _ in range(400):
            if await conn.fetchval("SELECT count(*) FROM planet_hours") == 2 and calls.count("listen") > 2:
                break
            await real_sleep(0.01)
        alive = [not t.done() for t in tasks]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await conn.close()
        return alive

    assert asyncio.run(go()) == [True, True]
    assert hours(world) == [1, 2]


def test_48_countries_keep_up_with_real_time(api, make_planet, make_players):
    planet, players = make_planet(48), make_players(48)
    for n, player in enumerate(players):
        assert claim(api, planet, n, player, country_name=f"Land {n}").status_code == 201

    async def go():
        conn = await connect(api)
        started = time.perf_counter()
        now = datetime.now(UTC) + timedelta(hours=24, minutes=5)
        assert await clock.Clock().run_due(conn, now) == 24
        await conn.close()
        return (time.perf_counter() - started) / 24

    seconds = asyncio.run(go())
    print(f"\n{seconds * 1000:.0f} ms per hour of 48 countries")
    assert seconds < 5  # real time allows 3,600; the first save after an outage must also be quick
    sound(api)


def test_dashboard_after_a_day(world):
    async def go():
        conn = await connect(world)
        start = await conn.fetchval("SELECT started_at FROM planets")
        c = clock.Clock()
        await c.run_due(conn, start + timedelta(hours=1))
        early = world.get(f"countries/{country}/dashboard", headers=world.players[0]).json()
        await c.run_due(conn, start + timedelta(hours=24))
        await c.run_due(conn, start + timedelta(hours=25))
        await conn.close()
        return early

    country = world.get("me/countries", headers=world.players[0]).json()["countries"][0]["id"]
    first = asyncio.run(go())
    assert first["needs_percent"]["water"] == 100 and first["welfare"] is None
    assert "first daily report" in first["briefing"][0]["text"]
    d = world.get(f"countries/{country}/dashboard", headers=world.players[0]).json()
    assert len(d["days"]) == 1 and 0 < d["welfare"] <= 100 and d["needs_percent"]["health"] == 20
    assert (d["planet"]["day"], d["planet"]["hour"]) == (2, 1)
    assert any("Clinics serve 20%" in n["text"] for n in d["briefing"])


def test_live_updates_reach_the_client(world):
    token = world.players[0]["Authorization"].split()[1]
    with world.websocket_connect("/api/v1/events") as socket:
        socket.send_json({"token": token, "planet": world.planet})
        first = socket.receive_json()
        claim(world, world.planet, 2, world.players[2], country_name="Third Land")
        second = socket.receive_json()
        while second["version"] == first["version"]:  # a wake-up from connecting changes nothing
            second = socket.receive_json()
    assert first["type"] == "planet" and second["version"] == first["version"] + 1


@pytest.mark.parametrize("hello", ['{"token": "wrong", "planet": "x"}', "not json", "[]", "{}"])
def test_live_updates_need_a_session(world, hello):
    with world.websocket_connect("/api/v1/events") as socket:
        socket.send_text(hello)
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    assert closed.value.code == 4401


def test_closed_sockets_are_forgotten(world):
    token = world.players[0]["Authorization"].split()[1]
    for _ in range(3):
        with world.websocket_connect("/api/v1/events") as socket:
            socket.send_json({"token": token, "planet": world.planet})
            socket.receive_json()
    hub: events.Hub = world.app.state.hub
    for _ in range(100):
        if not any(hub.waiting.values()):
            return
        time.sleep(0.02)
    raise AssertionError("sockets are still registered")


def test_players_hear_only_what_concerns_them(world):
    """A decision wakes only its own player, an order the market page, and an hour everyone."""

    def lead(n):
        return world.get("me/countries", headers=world.players[n]).json()["countries"][0]["id"]

    def decide(n, method, path, body, key):
        reply = world.request(
            method,
            f"countries/{lead(n)}/{path}",
            headers=world.players[n] | {"Idempotency-Key": key},
            json=body,
        )
        assert reply.status_code in (200, 201), reply.text

    hello = {
        "token": world.players[0]["Authorization"].split()[1],
        "planet": world.planet,
        "country": lead(0),
    }
    with world.websocket_connect("/api/v1/events") as socket:
        socket.send_json(hello)
        assert socket.receive_json()["about"] == ["all"]
        time.sleep(0.5)  # the hub wakes everybody once when it has connected
        decide(0, "PUT", "staffing/farm", {"percent": 70}, "first-staff")
        while socket.receive_json()["about"] != ["own"]:
            pass
        decide(1, "PUT", "staffing/farm", {"percent": 90}, "other-staff")  # not for me
        decide(0, "PUT", "staffing/farm", {"percent": 80}, "mine-staff")
        mine = socket.receive_json()
        sale = {"resource": "food", "side": "sell", "lots": 5, "price_minor": 150_000, "hours": 24}
        decide(1, "POST", "orders", sale, "other-order")
        market = socket.receive_json()

        async def hour():
            conn = await connect(world)
            start = await conn.fetchval("SELECT started_at FROM planets")
            await clock.Clock().run_due(conn, start + timedelta(hours=1))
            await conn.close()

        asyncio.run(hour())
        later = socket.receive_json()
    assert (mine["about"], market["about"], later["about"]) == (["own"], ["market"], ["all"])


def test_live_updates_refuse_a_foreign_country(world):
    theirs = world.get("me/countries", headers=world.players[1]).json()["countries"][0]["id"]
    hello = {"token": world.players[0]["Authorization"].split()[1], "planet": world.planet, "country": theirs}
    with world.websocket_connect("/api/v1/events") as socket:
        socket.send_json(hello)
        with pytest.raises(WebSocketDisconnect):
            socket.receive_json()


def test_old_money_records_are_summed_up_without_changing_a_sum(world):
    sums = """SELECT account, memo, (minute - 1) / 1440 AS day, sum(amount)::bigint AS amount
              FROM ledger_postings p JOIN ledger_transactions t
              ON (t.planet_id, t.id) = (p.planet_id, p.transaction_id)
              GROUP BY 1, 2, 3 HAVING sum(amount) <> 0 ORDER BY 1, 2, 3"""

    async def go():
        conn = await connect(world)
        start = await conn.fetchval("SELECT started_at FROM planets")
        c = clock.Clock()
        for day in range(1, 14):
            await c.run_due(conn, start + timedelta(days=day))
        before = [tuple(r) for r in await conn.fetch(sums)]
        count = await conn.fetchval("SELECT count(*) FROM ledger_postings")
        rounds = 0
        while await clock.sum_old_records(conn):
            rounds += 1
        after = [tuple(r) for r in await conn.fetch(sums)]
        left = await conn.fetchval("SELECT count(*) FROM ledger_postings")
        again = await PlanetStore.load(conn, world.planet, load_catalog())
        await again.advance_hour(conn)  # and the planet goes on
        with pytest.raises(asyncpg.RaiseError):
            await conn.execute("DELETE FROM ledger_postings")
        await conn.close()
        return before, after, count, left, rounds

    before, after, count, left, rounds = asyncio.run(go())
    assert before == after and rounds == 3 and left < count * 0.85
    sound(world)
