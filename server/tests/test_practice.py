"""The tutorial's private planet (decision U1 of Stage 4): real rules, own time, and no trace afterwards."""

import asyncio
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
from app.workers import clock
from test_claims import claim, sound
from test_commands import call, code, ok


def practice(api, who, method="GET", route="", **body):
    return ok(api.request(method, "practice" + route, headers=who, json=body or None))["practice"]


def finish(api, who):
    """Play the whole tutorial through the public API."""
    p = practice(api, who, "POST")
    path = f"countries/{p['country']['id']}"
    assert (p["step"], p["finished"]) == (1, False)
    assert practice(api, who, "POST", "/read", step=1)["step"] == 2
    assert practice(api, who, "POST", "/read", step=1)["step"] == 2  # twice is not two steps
    ok(call(api, "POST", f"{path}/projects", who, {"type": "farm", "max_price_minor": 10**12}, "build-farm"))
    assert practice(api, who)["building"]
    assert practice(api, who, "POST", "/advance", hours=4)["step"] == 3
    m = ok(api.get(f"{path}/management", headers=who))
    assert any("Consumer workshop" in x["text"] and "fuel" in x["text"] for x in m["warnings"])
    assert practice(api, who, "POST", "/read", step=3)["step"] == 4
    fuel = next(g for g in ok(api.get(f"{path}/trade", headers=who))["goods"] if g["resource"] == "fuel")
    order = {"resource": "fuel", "side": "buy", "lots": 10, "price_minor": fuel["sell"][0]["price_minor"]}
    ok(call(api, "POST", f"{path}/orders", who, order | {"max_total_minor": 10**9}, "buy-fuel"))
    assert practice(api, who)["on_the_way"]
    assert practice(api, who, "POST", "/advance", hours=1)["step"] == 5
    m = ok(api.get(f"{path}/management", headers=who))
    assert next(b for b in m["buildings"] if b["type"] == "consumer_workshop")["running_percent"] > 0
    body = ok(api.get(f"{path}/autopilot", headers=who))["suggestion"]
    ok(call(api, "PUT", f"{path}/autopilot", who, body, "autopilot-1"))
    return practice(api, who)


def test_the_whole_tutorial(api, make_players):
    [ann] = make_players(1)
    assert not ok(api.get("me", headers=ann))["practiced"] and practice(api, ann) is None
    p = finish(api, ann)
    assert p["finished"] and ok(api.get("me", headers=ann))["practiced"]
    sound(api)
    assert api.request("DELETE", "practice", headers=ann).status_code == 204
    assert practice(api, ann) is None


def test_nothing_is_left_and_nothing_real_changes(api, make_planet, make_players):
    real, [ann, bob] = make_planet(3), make_players(2)
    claim(api, real, 0, bob)
    tables = [
        r["table_name"]
        for r in api.sql(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND "
            "table_type = 'BASE TABLE' AND table_name NOT IN "
            "('users', 'sessions', 'attempts', 'spatial_ref_sys')"
        )
    ]

    def rows():
        return {
            t: api.sql(f"SELECT md5(string_agg(t::text, '' ORDER BY t::text)) FROM \"{t}\" t")[0][0]
            for t in tables
        }

    before = rows()
    finish(api, ann)
    assert (
        api.get("planets").json()["planets"][0]["id"] == real
        and len(api.get("planets").json()["planets"]) == 1
    )
    assert ok(api.get("me/countries", headers=ann))["countries"] == []
    practice(api, ann, "POST")  # starting again replaces the old one
    assert len(api.sql("SELECT FROM planets WHERE practice_user IS NOT NULL")) == 1
    api.request("DELETE", "practice", headers=ann)
    assert rows() == before


def test_the_history_of_real_planets_still_cannot_be_deleted(api, make_planet, make_players):
    real, [ann] = make_planet(3), make_players(1)
    claim(api, real, 0, ann)
    practice(api, ann, "POST")
    for table in ("ledger_transactions", "ledger_postings", "planet_maps"):
        with pytest.raises(asyncpg.RaiseError):
            api.sql(f"DELETE FROM {table} WHERE planet_id = $1", real)
        with pytest.raises(asyncpg.RaiseError):
            api.sql(f"UPDATE {table} SET planet_id = planet_id")


def test_only_the_player_moves_its_time(api, make_players):
    ann, bob = make_players(2)
    p = practice(api, ann, "POST")
    path = f"countries/{p['country']['id']}"

    async def tick():
        conn = await asyncpg.connect(api.database_url)
        count = await clock.Clock().run_due(conn, datetime.now(UTC) + timedelta(days=2))
        await conn.close()
        return count

    assert asyncio.run(tick()) == 0
    api.sql("UPDATE planets SET started_at = started_at - interval '3 days'")  # the player had a long break
    ok(
        call(
            api, "POST", f"{path}/purchases", ann, {"resource": "stone", "lots": 1, "max_total_minor": 10**9}
        )
    )
    assert ok(api.get(f"{path}/dashboard", headers=ann))["planet"]["practice"]
    assert code(api.get(f"{path}/dashboard", headers=bob)) == (403, "FORBIDDEN")
    assert api.post("practice/advance", headers=bob, json={"hours": 1}).status_code == 404
    assert api.post("practice/advance", headers=ann, json={"hours": 25}).status_code == 422
    planet = p["country"]["planet_id"]
    assert claim(api, planet, 1, bob).status_code == 404


def test_slow_players_can_finish_too(api, make_players):
    """Days pass before the fuel is bought, and a whole day after it: the workshop has used it up by then."""
    [ann] = make_players(1)
    path = f"countries/{practice(api, ann, 'POST')['country']['id']}"
    practice(api, ann, "POST", "/read", step=1)
    ok(call(api, "POST", f"{path}/projects", ann, {"type": "farm", "max_price_minor": 10**12}, "build-farm"))
    for _ in range(12):
        practice(api, ann, "POST", "/advance", hours=24)
    assert practice(api, ann, "POST", "/read", step=3)["step"] == 4
    fuel = next(g for g in ok(api.get(f"{path}/trade", headers=ann))["goods"] if g["resource"] == "fuel")
    assert fuel["sell"]
    order = {"resource": "fuel", "side": "buy", "lots": 1, "price_minor": fuel["sell"][0]["price_minor"]}
    ok(call(api, "POST", f"{path}/orders", ann, order | {"max_total_minor": 10**9}, "buy-fuel"))
    assert practice(api, ann, "POST", "/advance", hours=24)["step"] == 5


def test_a_practice_planet_ends_after_thirty_days(api, make_players):
    [ann] = make_players(1)
    practice(api, ann, "POST")
    for _ in range(29):
        practice(api, ann, "POST", "/advance", hours=24)
    assert code(api.post("practice/advance", headers=ann, json={"hours": 1}))[1] == "OVER_CAP"
