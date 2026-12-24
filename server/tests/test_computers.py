"""Computer-run countries: decision T1 of the Stage 3 plan."""

import asyncio
import json
from functools import partial
from uuid import UUID

import asyncpg
import pytest
from app.content import load_catalog
from app.domain import agents
from app.domain.errors import RuleError
from app.domain.rules import DAY, HOUR, Rules
from app.domain.world import World
from app.repositories.planet_store import PlanetStore
from app.services.planets import add_computers, want_computers
from test_accounts import owner
from test_claims import claim, sound
from test_commands import call, ok

from simulation_lab.experiments import OUT

PLANS = list(agents.STRATEGIES)


def fill(api, planet) -> int:
    async def go():
        conn = await asyncpg.connect(api.database_url)
        try:
            return await add_computers(conn, UUID(planet))
        finally:
            await conn.close()

    return asyncio.run(go())


def world(n=8):
    w = World(Rules(), load_catalog(), n, 5)
    for slot in range(n):
        c = w.activate(slot, f"c{slot:03d}", position=slot * 2)
        agents.appoint(w, c, PLANS[slot % 5])
    return w


@pytest.mark.parametrize("people, computers", [(0, 8), (3, 5), (8, 0)])
def test_a_planet_is_filled_to_eight_active_countries(api, make_planet, make_players, people, computers):
    planet = make_planet(48)
    for n, player in enumerate(make_players(people)):
        assert claim(api, planet, n, player, country_name=f"Land {n}").status_code == 201
    assert fill(api, planet) == computers
    assert fill(api, planet) == 0  # asking again changes nothing
    listed = api.get("planets").json()["planets"][0]
    assert (listed["claimed"], listed["computer"], listed["free"]) == (people, computers, 40)
    sound(api)


def test_an_alpha_planet_keeps_half_of_its_places_for_people(api, make_planet, make_players):
    """Decision W3 of Stage 5: 24 computer-run countries from the start, 24 places for people."""
    planet = make_planet(48, computers=24, speed=4)
    assert fill(api, planet) == 24
    free = _free(api, planet)
    assert len(free) == 24
    lands = {c["slot"]: c for c in api.get(f"planets/{planet}/charters").json()["charters"]}
    assert len({lands[s]["profile"] for s in free}) == 3  # people can still choose their kind of land
    for slot, player in zip(free, make_players(24), strict=True):
        assert claim(api, planet, slot, player, country_name=f"Land {slot}").status_code == 201
        assert fill(api, planet) == 0  # people never bring more computers, or lose their places to them
    listed = api.get("planets").json()["planets"][0]
    assert (listed["claimed"], listed["computer"], listed["free"], listed["speed"]) == (24, 24, 0, 4)
    sound(api)


def test_a_running_planet_gets_more_computers(api, make_planet, make_players):
    """Owner request: more countries. Nobody loses a place, and the player's country stays as it is."""
    planet = make_planet(48)
    [player] = make_players(1)
    mine = claim(api, planet, 7, player, country_name="Mine").json()["country"]["id"]
    assert fill(api, planet) == 7
    before = api.sql("SELECT * FROM countries WHERE id = 'c007'") or api.sql("SELECT * FROM countries")
    want = partial(owner, api, want_computers, "Nova Terra")
    for wrong in (25, 6):  # more than half; fewer than there are
        with pytest.raises(RuleError):
            want(wrong)
    with pytest.raises(RuleError):
        owner(api, want_computers, "Elsewhere", 24)
    want(24)
    assert fill(api, planet) == 17
    assert fill(api, planet) == 0
    listed = api.get("planets").json()["planets"][0]
    assert (listed["claimed"], listed["computer"], listed["free"]) == (1, 24, 23)
    ids = [r["id"] for r in before]
    assert api.sql("SELECT * FROM countries WHERE id = ANY($1)", ids) == before
    assert api.get(f"countries/{mine}/dashboard", headers=player).status_code == 200
    sound(api)


def test_a_planet_of_120_countries(api, make_planet, make_players):
    planet = make_planet(120, seed=5, computers=60)
    assert fill(api, planet) == 60
    lands = api.get(f"planets/{planet}/charters").json()["charters"]
    assert len(lands) == 120 == len({c["land_name"] for c in lands})
    assert {c["profile"] for c in lands if not c["claimed"]} == {"plains", "mountain", "coast"}
    [player] = make_players(1)
    slot = _free(api, planet)[-1]
    assert claim(api, planet, slot, player, country_name="Mine").status_code == 201
    sound(api)


def test_the_alpha_planet_was_simulated_with_these_rules():
    """Exit criterion of J2: 30 seeds, 24 computer-run countries and 24 players of mixed activity."""
    report = json.loads((OUT / "stage5.json").read_text(encoding="utf-8"))
    assert report["rules_hash"] == Rules().hash and report["seeds"] == 30 and report["repeatable"]
    for day in ("30", "90"):
        r = report["with_computers"][day]
        for group in (r["players"], r["computers"], *r["by_activity"].values()):
            assert group["solvent"] == group["covered"] == 100.0
        # The computers bring trade, and hardly change how well people do.
        alone = report["players_alone"][day]
        assert r["lots_week"] > 2 * alone["lots_week"]
        assert abs(r["players"]["ndi"] - alone["players"]["ndi"]) < 2


def test_computers_never_get_more_than_half(make_planet):
    with pytest.raises(RuleError):
        make_planet(5, computers=3)


def test_a_small_planet_stays_free_for_people(api, make_planet):
    assert fill(api, make_planet(5)) == 0


def test_every_country_starts_with_the_same_package(api, make_planet, make_players):
    planet, [ann] = make_planet(48), make_players(1)
    fill(api, planet)
    claim(api, planet, _free(api, planet)[0], ann)
    paid = api.sql(
        """SELECT p.account, sum(p.amount) AS total FROM ledger_postings p JOIN ledger_transactions t
           ON t.planet_id = p.planet_id AND t.id = p.transaction_id
           WHERE t.memo = 'activation' AND p.account LIKE 'charter:%' GROUP BY 1"""
    )
    assert len(paid) == 9 and len({r["total"] for r in paid}) == 1


def _free(api, planet):
    return [c["slot"] for c in api.get(f"planets/{planet}/charters").json()["charters"] if not c["claimed"]]


def test_they_are_labelled_everywhere_and_belong_to_nobody(api, make_planet, make_players):
    planet, [ann] = make_planet(48), make_players(1)
    fill(api, planet)
    lands = api.get(f"planets/{planet}/charters").json()["charters"]
    run = [c for c in lands if c["claimed"]]
    assert len(run) == 8 and all(c["country"]["computer"] and c["country"]["player"] is None for c in run)
    assert claim(api, planet, run[0]["slot"], ann).json()["error"]["code"] == "CHARTER_UNAVAILABLE"
    mine = claim(api, planet, _free(api, planet)[0], ann).json()["country"]["id"]
    assert api.get(f"countries/{run[0]['id']}/dashboard", headers=ann).status_code == 403
    api.sql("UPDATE countries SET stage = 3")
    view = ok(call(api, "GET", f"countries/{mine}/trade", ann))
    others = [c for c in view["countries"] if c["computer"]]
    assert len(others) == 8 and all("(computer)" in c["name"] and not c["can_sign"] for c in others)
    terms = {"side": "sell", "resource": "food", "lots": 5, "price_minor": 170_000, "days": 3}
    body = terms | {"partner_slot": run[0]["slot"]}
    problem = ok(call(api, "POST", f"countries/{mine}/contracts/preview", ann, body))["problem"]
    assert problem["code"] == "RULE_FORBIDDEN"


def test_they_trade_within_the_same_limits_as_players():
    w = world()
    for hour in range(1, 20 * 24 + 1):
        w.run_until(hour * HOUR)
        for cid in w.countries:
            assert sum(o.cid == cid for o in w.orders) <= w.rules.open_orders
    assert w.trade_count and all(c.completed for c in w.countries.values())
    for _, res, price, _ in w.trades:
        reference = w.catalog.resources[res].price
        assert reference // 2 <= price <= reference * 2
    assert all(d["defaults"] == 0 for c in w.countries.values() for d in c.history)
    w.check()


def test_they_act_twice_a_day_only():
    w = world(2)
    w.run_until(DAY)
    count = w.command_count
    w.run_until(DAY + 11 * HOUR)
    assert w.command_count == count


def test_a_restart_changes_nothing():
    a, b = world(4), world(4)
    a.run_until(4 * DAY)
    for step in range(1, 17):
        b.run_until(step * 6 * HOUR)
        b = World.loads(b.dumps(), b.rules, b.catalog)
    assert a.state_hash == b.state_hash


def test_a_restart_from_the_database_changes_nothing(api, make_planet):
    planet = UUID(make_planet(48))
    fill(api, str(planet))

    async def go():
        conn = await asyncpg.connect(api.database_url)
        whole = (await PlanetStore.load(conn, planet, load_catalog())).world
        whole.run_until(2 * DAY)
        for _ in range(48):
            await (await PlanetStore.load(conn, planet, load_catalog())).advance_hour(conn)
        saved = (await PlanetStore.load(conn, planet, load_catalog())).world
        await conn.close()
        return whole.state_hash, saved.state_hash

    a, b = asyncio.run(go())
    assert a == b
    sound(api)


def test_a_lab_without_fuel_does_not_stop_medicine_purchases():
    w = World(Rules(), load_catalog(), 1, 5)
    c = w.activate(0, "c000")
    c.bld["medicine_lab"], c.trades = [1, 0, 0], 1
    for res in ("fuel", "medicine"):
        w.goods.remove(c.acct("firm"), res, w.goods.have(c.acct("firm"), res), "test")
    agents.Agent("c000", "care", 0).cover_essentials(w, c)
    assert w.goods.have(c.acct("gov"), "medicine") + c.incoming > 0


def test_a_player_country_is_never_touched():
    w = World(Rules(), load_catalog(), 1, 5)
    w.activate(0, "c000")
    w.run_until(DAY)
    assert w.command_count == 0
    with pytest.raises(RuleError):
        w.submit(
            "k", "c000", "contract_offer", partner="c000", side="buy", res="food", qty=1, price=1, days=3
        )
