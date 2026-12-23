import asyncio
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import asyncpg
import pytest
from app.domain.rules import C
from app.services import claims
from test_planet_store import Failing, assert_sound

FLAG = {"pattern": "bands", "colors": ["#1b3a5c", "#ffffff", "#C9A227"], "emblem": "star"}
BODY = {"country_name": "Northhaven", "capital_name": "Port Haven", "flag": FLAG, "focus": "food"}


def claim(api, planet, slot, player, key="first-key", **change):
    headers = player | {"Idempotency-Key": key}
    return api.post(f"planets/{planet}/charters/{slot}/claim", json=BODY | change, headers=headers)


def sound(api):
    async def go():
        conn = await asyncpg.connect(api.database_url)
        await assert_sound(conn)
        await conn.close()

    asyncio.run(go())


def test_claim_gives_the_exact_starting_package(api, make_planet, make_players):
    planet, [ann] = make_planet(), make_players(1)
    r = claim(api, planet, 1, ann)
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["money_minor"] == {
        "treasury": 120_000_000 * C,
        "companies": 60_000_000 * C,
        "households": 40_000_000 * C,
        "public_debt": 0,
    }
    assert d["stock_lots"]["food"] == 3000 and d["stock_lots"]["medicine"] == 150
    assert sum(b["count"] for b in d["buildings"]) == 57 and d["food_reserve_days"] == 3
    assert d["country"]["name"] == "Northhaven" and d["needs_percent"]["food"] is None
    assert d["storage_lots"] == {"used": 5340, "capacity": 15000}
    listed = api.get(f"planets/{planet}/charters").json()["charters"][1]
    assert listed["claimed"] and listed["country"]["name"] == "Northhaven"
    assert "email" not in json.dumps(listed) and "money" not in json.dumps(listed)
    assert api.get("me/countries", headers=ann).json()["countries"][0]["slot"] == 1
    sound(api)


def test_a_hundred_simultaneous_claims_give_one_owner(api, make_planet, make_players):
    planet, players = make_planet(48), make_players(100)
    with ThreadPoolExecutor(100) as pool:
        replies = list(
            pool.map(lambda n: claim(api, planet, 7, players[n], country_name=f"Land {n}"), range(100))
        )
    codes = Counter((r.status_code, r.json().get("error", {}).get("code")) for r in replies)
    assert codes == {(201, None): 1, (409, "CHARTER_UNAVAILABLE"): 99}
    assert len(api.sql("SELECT FROM countries")) == 1
    assert api.sql("SELECT balance FROM accounts WHERE name = 'charter:7'")[0]["balance"] == 0
    assert len(api.sql("SELECT FROM ledger_transactions WHERE memo = 'activation'")) == 1
    sound(api)


def test_one_player_cannot_take_several_countries_at_once(api, make_planet, make_players):
    planet, [ann] = make_planet(6), make_players(1)
    with ThreadPoolExecutor(6) as pool:
        replies = list(
            pool.map(lambda s: claim(api, planet, s, ann, f"key-of-{s}", country_name=f"Land {s}"), range(6))
        )
    assert sorted(r.status_code for r in replies) == [201] + [409] * 5
    assert {r.json()["error"]["code"] for r in replies if r.status_code == 409} == {"DUPLICATE_CHARTER"}
    sound(api)


def test_retries_return_the_same_country_and_pay_once(api, make_planet, make_players):
    planet, [ann] = make_planet(), make_players(1)
    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(lambda _: claim(api, planet, 0, ann), range(8)))
    assert {r.status_code for r in replies} == {201}
    assert len({r.json()["country"]["id"] for r in replies}) == 1
    assert len(api.sql("SELECT FROM ledger_transactions WHERE memo = 'activation'")) == 1
    assert claim(api, planet, 0, ann, "another-key").json()["error"]["code"] == "DUPLICATE_CHARTER"


def test_a_crash_at_any_point_of_a_claim_leaves_no_trace(api, make_planet, make_players):
    planet = UUID(make_planet())
    make_players(1)
    user = api.sql("SELECT id FROM users")[0]["id"]

    async def go():
        conn = await asyncpg.connect(api.database_url)
        for n in range(200):
            try:
                await claims.claim(
                    Failing(conn, n), user, planet, 0, "crash-key", "Land", "City", FLAG, "food"
                )
                break
            except ConnectionError:
                assert await conn.fetchval("SELECT count(*) FROM countries") == 0
                assert await conn.fetchval("SELECT count(owner_id) FROM charters") == 0
                assert await conn.fetchval("SELECT balance FROM accounts WHERE name = 'charter:0'") > 0
        await conn.close()
        return n

    assert asyncio.run(go()) > 20
    assert len(api.sql("SELECT FROM countries")) == 1
    sound(api)


def test_only_the_president_sees_the_dashboard(api, make_planet, make_players):
    planet, [ann, bob] = make_planet(), make_players(2)
    country = claim(api, planet, 0, ann).json()["country"]["id"]
    path = f"countries/{country}/dashboard"
    assert api.get(path, headers=ann).status_code == 200
    r = api.get(path, headers=bob)
    assert r.status_code == 403 and "Northhaven" not in r.text
    assert api.get(path).status_code == 401
    assert api.get("me/countries", headers=bob).json() == {"countries": []}


@pytest.mark.parametrize(
    "slot, change, status",
    [
        (99, {}, 404),
        (-1, {}, 404),
        (0, {"country_name": "x"}, 422),
        (0, {"capital_name": "<script>"}, 422),
        (0, {"focus": "conquest"}, 422),
        (0, {"flag": FLAG | {"colors": ["red", "white", "blue"]}}, 422),
        (0, {"flag": FLAG | {"pattern": "skull"}}, 422),
        (1, {"country_name": "NORTHHAVEN"}, 409),
    ],
)
def test_bad_claims_are_refused_without_effect(api, make_planet, make_players, slot, change, status):
    planet, [ann, bob] = make_planet(), make_players(2)
    claim(api, planet, 2, ann)
    before = api.sql("SELECT version FROM planets")
    assert claim(api, planet, slot, bob, **change).status_code == status
    assert api.sql("SELECT version FROM planets") == before


def test_claims_wait_while_the_planet_catches_up(api, make_planet, make_players):
    planet, [ann] = make_planet(), make_players(1)
    api.sql("UPDATE planets SET started_at = now() - interval '12 hours'")
    r = claim(api, planet, 0, ann)
    assert r.status_code == 409 and "catching up" in r.json()["error"]["message"]
