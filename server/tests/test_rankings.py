"""Age groups, places, seasons and heritage: doc 16 sections 2 and 3, decision U4 of Stage 4."""

import asyncio
import json
from uuid import UUID

import asyncpg
from app.content import load_catalog
from app.domain import season
from app.domain.rules import DAY, HOUR, PPM, C, Rules
from app.domain.world import World
from app.repositories.planet_store import PlanetStore
from test_claims import claim, sound
from test_commands import hours


def planet(n=12, start=0):
    """Countries without a player's decisions, whose reports are then written by hand."""
    w = World(Rules(), load_catalog(), n + 2, 1)
    w.minute = start
    for i in range(n):
        w.activate(i, f"c{i:02d}", position=i % 19)
    return w


def days(w, score, count=7, **about):
    row = {"score": score, "gdp": C, "handled": 0, "tech": 0, "welfare": PPM // 2, "environment": PPM}
    row |= {"gov_cost": 0, "receipts": 1, "gov": 1, "debt_service": 0, "employment": 0, "shelter": 0}
    return [row | {"water": 0, "power": 0, "contracts": 0, "partners": 0} | about for _ in range(count)]


def test_places_ties_and_who_takes_part():
    w = planet(5)
    w.minute = 9 * DAY
    a, b, c, d, e = w.countries.values()
    a.history = days(w, 700_000)
    b.history = days(w, 700_000, welfare=PPM)  # the same score, but better welfare
    c.history = days(w, 700_000)  # exactly like a: they share a place
    d.history = days(w, 900_000, 6)  # only six whole days
    e.history, e.computer = days(w, 950_000), {"strategy": "care"}
    places = {r["id"]: r["places"].get("overall") for r in season.table(w)}
    assert places == {"c00": 2, "c01": 1, "c02": 2, "c03": None, "c04": None}


def test_only_countries_of_the_same_age_are_compared():
    w = planet(3)
    w.minute = 100 * DAY
    for c, activated in zip(w.countries.values(), (0, 41, 87), strict=True):  # 100, 59 and 13 days old
        c.activated = activated * DAY
        c.history = days(w, 1_000 * (activated + 1))
    assert [r["division"] for r in season.table(w)] == [2, 1, 0]
    assert all(r["places"]["overall"] == 1 for r in season.table(w))
    w.minute = 101 * DAY
    assert [r["division"] for r in season.table(w)] == [2, 2, 1]


def test_a_season_ends_once_with_medals_and_changes_no_money():
    w = planet(12)
    for n, c in enumerate(w.countries.values()):  # better welfare for some, by feeding fewer services
        c.target["education_center"] = PPM if n < 5 else 0
        c.target["clinic"] = PPM if n < 1 else 0
    twin = World.loads(w.dumps(), w.rules, w.catalog)
    w.run_until(60 * DAY - HOUR)
    assert season.number(w.rules, w.minute) == (1, 1)
    assert not any(c.heritage["medals"] for c in w.countries.values())
    w.run_until(62 * DAY)
    assert season.number(w.rules, w.minute) == (2, 58)
    first = w.countries["c00"].heritage["medals"]
    gold = {"season": 1, "division": "Established", "board": "welfare", "place": 1, "of": 12}
    assert gold in first and len([m for m in first if m["board"] == "welfare"]) == 1
    assert all(m["place"] == 2 for m in w.countries["c03"].heritage["medals"] if m["board"] == "welfare")
    # The same planet without seasons has exactly the same money and goods.
    object.__setattr__(twin.rules, "season_days", 10**6)
    try:
        twin.run_until(62 * DAY)
    finally:
        object.__setattr__(twin.rules, "season_days", 60)
    assert twin.ledger.balances == w.ledger.balances and twin.goods.to_state() == w.goods.to_state()


def test_a_small_group_gets_no_medals():
    w = planet(9)
    w.run_until(60 * DAY)
    assert not any(c.heritage["medals"] for c in w.countries.values())
    assert season.table(w)[0]["places"]["overall"] >= 1  # but it has a ranking


def test_firsts_and_records():
    w = planet(1, start=DAY + 5 * HOUR)
    c = w.countries["c00"]
    w.submit("b", "c00", "build", type="farm")
    w.submit("p", "c00", "purchase", res="stone", qty=1_000, actor="firm")
    w.run_until(6 * DAY)
    story = [(e["kind"], e["day"]) for e in c.heritage["story"]]
    assert story[:3] == [("founded", 2), ("built", 2), ("traded", 2)] and story[3][0] == "stage"
    assert len(story) == len(set(story))
    best = max(c.history[1:], key=lambda d: d["gdp"])
    assert c.heritage["records"]["gdp"] == [best["gdp"], best["day"]]


def test_rankings_and_profiles_are_public_and_survive_an_outage(api, make_planet, make_players):
    pid, players = make_planet(3), make_players(2)
    api.planet = pid
    for n, player in enumerate(players):
        claim(api, pid, n, player, country_name=f"Land {n}")
    before = api.get(f"planets/{pid}/rankings").json()
    assert before["season"] == {"number": 1, "days_left": 60, "days": 60}
    assert before["divisions"][0]["countries"][0]["values"]["overall"] is None

    async def straight():
        conn = await asyncpg.connect(api.database_url)
        w = (await PlanetStore.load(conn, UUID(pid), load_catalog())).world
        await conn.close()
        w.run_until(8 * DAY)
        return w

    w = asyncio.run(straight())
    for part in (50, 1, 100, 41):  # as if the server had stopped several times
        hours(api, part)
    r = api.get(f"planets/{pid}/rankings").json()
    group = r["divisions"][0]
    assert (group["name"], group["players"], len(group["countries"])) == ("Foundation", 2, 2)
    mine = next(c for c in group["countries"] if c["slot"] == 0)
    expected = sum(d["score"] for d in w.countries["c000"].history[-7:]) // 7
    assert mine["values"]["overall"] == round(expected / 10_000, 2) and mine["places"]["overall"] in (1, 2)
    assert sum(r["weights"].values()) == 100 and set(mine["parts"]) == set(r["weights"])
    p = api.get(f"planets/{pid}/countries/0/profile").json()
    assert p["story"][0] == {"day": 1, "kind": "founded"} and p["records"]["score"]["value"] > 0
    assert (
        "gov" not in p["records"] and "money" not in json.dumps([p, r]) and "email" not in json.dumps([p, r])
    )
    assert api.get(f"planets/{pid}/countries/2/profile").status_code == 404
    sound(api)
