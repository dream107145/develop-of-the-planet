import asyncio
import json

import asyncpg
import pytest
from app.content import load_catalog
from app.repositories.planet_store import PlanetStore
from app.services.planets import update_rules
from test_claims import claim


@pytest.fixture
def planet(make_planet):
    return make_planet(48)


def test_planet_list(api, planet):
    assert api.get("planets").json()["planets"][0] | {"started_at": ""} == {
        "id": planet,
        "name": "Nova Terra",
        "slots": 48,
        "claimed": 0,
        "computer": 0,
        "free": 48,
        "speed": 1,
        "minute": 0,
        "rules_version": "v3-stage4-3",
        "started_at": "",
    }


def test_postgis_agrees_that_the_map_is_sound(api, planet):
    row = api.sql(
        """SELECT count(*) AS n, bool_and(ST_IsValid(border)) AS valid, sum(ST_Area(border)) AS separate,
                  ST_Area(ST_Union(border)) AS joined, min(ST_Area(border)) / avg(ST_Area(border)) AS low,
                  max(ST_Area(border)) / avg(ST_Area(border)) AS high FROM charters"""
    )[0]
    assert row["n"] == 48 and row["valid"]
    assert row["separate"] == pytest.approx(row["joined"])  # neither overlaps nor double counting
    assert row["low"] >= 0.95 and row["high"] <= 1.05


def test_map_and_charters_can_be_read_without_signing_in(api, planet):
    r = api.get(f"planets/{planet}/map")
    m = r.json()
    assert "immutable" in r.headers["Cache-Control"] and len(r.content) < 400_000
    assert len(m["terrain"]) == len(m["elevation"]) == m["columns"] * m["rows"]
    border = m["regions"][0]["border"]
    assert len(m["regions"]) == 48 and border[:2] == border[-2:]
    data = api.get(f"planets/{planet}/charters").json()
    first = data["charters"][0]
    assert len(data["charters"]) == 48 and not first["claimed"] and first["country"] is None
    assert len(first["deposits"]) == 3 and 1 <= first["average_trade_hubs"] <= 10
    assert data["starting_package"]["money_total_c"] == 220_000_000
    assert data["starting_package"]["goods_millilots"]["medicine"] == 150_000


def test_unknown_planet(api):
    for path in ("map", "charters"):
        r = api.get(f"planets/00000000-0000-0000-0000-000000000000/{path}")
        assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_the_map_cannot_be_changed(api, planet):
    with pytest.raises(asyncpg.RaiseError):
        api.sql("UPDATE planet_maps SET width = 1")
    with pytest.raises(asyncpg.CheckViolationError):
        api.sql("UPDATE charters SET owner_id = NULL, country_name = 'Half claimed' WHERE slot = 0")


def test_the_plain_address_explains_where_the_game_is(api):
    page = api.get("http://testserver/")
    assert page.status_code == 200 and "opens in its own window" in page.text


def test_an_older_planet_moves_to_the_current_rules(api, make_planet, make_players):
    planet, [ann] = make_planet(3), make_players(1)
    assert claim(api, planet, 0, ann).status_code == 201
    old = api.sql("SELECT config::text AS c FROM rule_sets")[0]["c"].replace("v3-stage4-3", "v3-stage0-3")
    config = {k: v for k, v in json.loads(old).items() if k != "queue_minutes"}  # as Stage 1 stored it
    api.sql("INSERT INTO rule_sets VALUES ('5a4b914ed541', 'v3-stage0-3', $1)", json.dumps(config))
    api.sql("UPDATE planets SET rules_hash = '5a4b914ed541'")
    money = api.sql("SELECT name, balance FROM accounts ORDER BY name")

    async def go():
        conn = await asyncpg.connect(api.database_url)
        moved = [await update_rules(conn), await update_rules(conn)]
        store = await PlanetStore.load(conn, planet, load_catalog())
        await store.advance_hour(conn)
        await conn.close()
        return moved

    before = api.sql("SELECT rules_hash FROM planets")
    assert asyncio.run(go()) == [[("Nova Terra", "v3-stage0-3", "v3-stage4-3")], []]
    assert api.sql("SELECT rules_hash FROM planets") != before
    assert {r["name"] for r in money} <= {r["name"] for r in api.sql("SELECT name FROM accounts")}
