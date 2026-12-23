"""The Stage 3 exit gate. The first test plays through the public API only: no help from the database."""

import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import asyncpg
import pytest
from app.content import load_catalog
from app.domain.agents import STRATEGIES
from app.domain.rules import DAY, LOT, C, Rules
from app.repositories.planet_store import PlanetStore
from test_claims import claim, sound
from test_commands import call, hours, ok
from test_computers import _free, fill
from test_trade import good

from simulation_lab.experiments import OUT, covered, solvent
from simulation_lab.planet import Planet


def test_two_players_among_computers_trade_sign_and_go_away(api, make_planet, make_players):
    """Buy, agree a contract, switch the autopilot on, stay away for 48 hours: every C is accounted for."""
    planet, players = make_planet(48), make_players(2)
    api.planet = planet
    assert fill(api, planet) == 8
    paths = []
    for n, player in enumerate(players):
        r = claim(api, planet, _free(api, planet)[0], player, country_name=f"Land {n}")
        paths.append(f"countries/{r.json()['country']['id']}")
    (a, b), (ann, bob) = paths, players
    limits = {"max_price_minor": 10**12}
    for path, player in ((a, ann), (b, bob)):
        for n, kind in enumerate(("clinic", "education_center")):
            ok(call(api, "POST", f"{path}/projects", player, limits | {"type": kind}, f"build-{n}-long"))
    wish = {"resource": "stone", "lots": 5, "max_total_minor": 10**12}
    ok(call(api, "POST", f"{a}/purchases", ann, wish, "from-reserve"))

    # Bob buys timber from whoever sells it cheapest. The preview is the exact price.
    timber = good(ok(api.get(f"{b}/trade", headers=bob)), "timber")
    order = {"resource": "timber", "side": "buy", "lots": 10, "price_minor": timber["sell"][0]["price_minor"]}
    order["max_total_minor"] = 10**8
    p = ok(call(api, "POST", f"{b}/orders/preview", bob, order, None))
    assert p["problem"] is None and p["at_once_lots"] == 10
    before = ok(api.get(f"{b}/dashboard", headers=bob))["money_minor"]["companies"]
    ok(call(api, "POST", f"{b}/orders", bob, order, "buy-timber"))
    ok(call(api, "POST", f"{b}/orders", bob, order, "buy-timber"))  # an impatient second click
    after = ok(api.get(f"{b}/dashboard", headers=bob))["money_minor"]["companies"]
    assert before - after == p["total_minor"] == p["goods_minor"] + p["fee_minor"] + p["freight_minor"]
    assert p["fee_minor"] == p["goods_minor"] // 100

    hours(api, 72)  # three good days, a finished building and a delivery: civilization stage 2
    assert {ok(api.get(f"{x}/management", headers=h))["stage"] for x, h in ((a, ann), (b, bob))} == {2}
    slot = ok(api.get(f"{b}/dashboard", headers=bob))["country"]["slot"]
    terms = {"side": "sell", "resource": "food", "lots": 5, "price_minor": 1_700 * C, "days": 2}
    ok(call(api, "POST", f"{a}/contracts", ann, terms | {"partner_slot": slot}, "contract-1"))
    offer = ok(api.get(f"{b}/trade", headers=bob))["contracts"][0]
    ok(call(api, "POST", f"{b}/contracts/{offer['id']}/accept", bob, {"payer": "companies"}, "accept-1"))

    for path, player in ((a, ann), (b, bob)):
        body = ok(api.get(f"{path}/autopilot", headers=player))["suggestion"]
        ok(call(api, "PUT", f"{path}/autopilot", player, body, "autopilot-1"))
    hours(api, 48)
    for path, player in ((a, ann), (b, bob)):
        d = ok(api.get(f"{path}/dashboard", headers=player))
        assert min(d["needs_percent"][k] for k in ("food", "water", "shelter", "power")) >= 99
        view = ok(api.get(f"{path}/trade", headers=player))
        assert view["contracts"] == []  # both deliveries were made
        partner = next(c for c in view["countries"] if c["reliability_percent"] is not None)
        assert partner["reliability_percent"] == 100
        books = ok(api.get(f"{path}/ledger", headers=player))["accounts"]
        for table in books.values():
            for day in table:
                assert day["opening_minor"] + sum(x["minor"] for x in day["lines"]) == day["closing_minor"]
    sound(api)


def test_partial_fills_and_retries_lose_and_double_nothing(api, make_planet, make_players):
    """One seller of 100 lots, six buyers of 30, and every request sent four times at once."""
    planet, players = make_planet(7), make_players(7)
    api.planet = planet
    paths = []
    for n, player in enumerate(players):
        r = claim(api, planet, n, player, country_name=f"Land {n}")
        paths.append(f"countries/{r.json()['country']['id']}")
    sell = {"resource": "food", "side": "sell", "lots": 100, "price_minor": 1_700 * C, "hours": 6}
    buy = {"resource": "food", "side": "buy", "lots": 30, "price_minor": 1_700 * C, "hours": 6}
    buy["max_total_minor"] = 100_000 * C
    goods = "SELECT sum(available + reserved + in_transit)::bigint FROM inventories WHERE resource = 'food'"
    money = "SELECT sum(balance)::bigint FROM accounts WHERE name <> 'genesis'"
    before = api.sql(goods)[0][0], api.sql(money)[0][0]

    def send(n):
        n %= 7
        return call(api, "POST", f"{paths[n]}/orders", players[n], buy if n else sell, "once-only")

    with ThreadPoolExecutor(14) as pool:
        assert {r.status_code for r in pool.map(send, range(28))} == {201}
    assert api.sql("SELECT sum(qty)::int FROM shipments")[0][0] == 100 * LOT
    assert api.sql('SELECT sum("left")::int FROM orders')[0][0] == 80 * LOT
    assert (api.sql(goods)[0][0], api.sql(money)[0][0]) == before
    sound(api)
    hours(api, 7)
    assert not api.sql("SELECT FROM orders") and not api.sql("SELECT FROM shipments")
    traded = sum(r["qty"] for r in api.sql("SELECT qty FROM trades"))
    assert traded == 100 * LOT and api.sql(money)[0][0] == before[1]
    sound(api)


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_every_strategy_is_viable(strategy):
    """Doc 11 asks for three viable strategies. The 30-seed report has the full numbers."""
    names = list(STRATEGIES)
    first = names.index(strategy)
    p = Planet(1, [(names[(first + n) % 5], "plains", 1.0) for n in range(8)])
    p.run(30)
    c = p.w.countries["n00"]
    assert p.agents["n00"].strategy == strategy
    assert c.stage == 3 and covered(c.history) and solvent(c.history)


def test_the_hourly_update_stays_fast_after_months_of_trades(api, make_planet):
    planet = UUID(make_planet(48))

    async def go():
        conn = await asyncpg.connect(api.database_url)
        store = await PlanetStore.load(conn, planet, load_catalog())
        for land in await conn.fetch("SELECT slot, position, quality, deposits FROM charters ORDER BY slot"):
            store.world.activate(
                land["slot"],
                f"c{land['slot']:03d}",
                json.loads(land["quality"]),
                land["position"],
                tuple(land["deposits"]),
            )
        store.world.run_until(DAY)
        await store.save(conn)
        # Half a year: 1,000 trades and 1,000 commands a day, and a daily report for every country.
        await conn.execute(
            """INSERT INTO trades SELECT $1, n, 0, 'timber', 90000, 1000 FROM generate_series(0, 179999) n""",
            planet,
        )
        await conn.execute(
            "INSERT INTO commands SELECT $1, 'old/' || n, n, 'null' FROM generate_series(0, 179999) n", planet
        )
        columns = [
            r["column_name"]
            for r in await conn.fetch(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'country_days'"
            )
        ]
        values = ", ".join("day - n" if c == "day" else f'"{c}"' for c in columns)
        names = ", ".join(f'"{c}"' for c in columns)
        await conn.execute(
            f"INSERT INTO country_days ({names}) SELECT {values} FROM country_days, generate_series(1, 180) n"
        )
        await conn.execute("UPDATE planets SET minute = minute")
        started = time.perf_counter()
        store = await PlanetStore.load(conn, planet, load_catalog())
        loaded = time.perf_counter()
        await store.advance_hour(conn)
        done = time.perf_counter()
        await store.advance_hour(conn)
        await conn.close()
        return loaded - started, done - loaded, time.perf_counter() - done

    load, first, second = asyncio.run(go())
    print(f"\nload {load * 1000:.0f} ms, hours {first * 1000:.0f} and {second * 1000:.0f} ms")
    assert load < 10 and first < 5 and second < 5


def test_the_measured_targets_are_met():
    """The numbers of the gate that need many planets come from the latest 30-seed report, made with these exact rules."""
    report = json.loads((OUT / "stage4.json").read_text(encoding="utf-8"))
    assert report["rules_hash"] == Rules().hash and report["seeds"] >= 30 and report["repeatable"]
    viable = [
        s for s, r in report["strategy90"].items() if r["stage3"] == r["solvent"] == r["covered"] == 100
    ]
    assert len(viable) >= 3
    supply = [d["clinic_supply"] for d in report["by_day"].values()]
    assert report["clinic_supply"]["1-30"] >= 90 and report["clinic_supply"]["31-90"] >= 90
    assert min(supply[2:]) >= 90  # clinics order their first medicine on day 1 or 2
    assert all(abs(report["offline"][k]) <= 10 for k in ("welfare", "treasury"))
