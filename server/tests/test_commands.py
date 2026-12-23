import asyncio
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import asyncpg
import pytest
from app.content import load_catalog
from app.domain.rules import LOT, C
from app.repositories.planet_store import PlanetStore
from app.services import commands
from app.services.management import describe
from helpers import world
from test_claims import claim, sound
from test_planet_store import Failing


@pytest.fixture
def land(api, make_planet, make_players):
    """Two countries with their presidents."""
    planet, players = make_planet(3), make_players(2)
    out = []
    for n, p in enumerate(players):
        r = claim(api, planet, n, p, country_name=f"Land {n}")
        out.append((f"countries/{r.json()['country']['id']}", p))
    api.planet = planet
    return out


def hours(api, count):
    async def go():
        conn = await asyncpg.connect(api.database_url)
        store = await PlanetStore.load(conn, UUID(api.planet), load_catalog())
        for _ in range(count):
            await store.advance_hour(conn)
        await conn.close()

    asyncio.run(go())


def call(api, method, path, who, body=None, key="command-1"):
    return api.request(method, path, json=body, headers=who | ({"Idempotency-Key": key} if key else {}))


def ok(reply):
    assert reply.status_code in (200, 201), reply.text
    return reply.json()


def code(reply):
    return reply.status_code, reply.json()["error"]["code"]


def snapshot(api):
    tables = "accounts inventories projects shipments countries country_buildings country_commands".split()
    return {t: api.sql(f"SELECT * FROM {t} ORDER BY 1, 2, 3") for t in tables}


FARM = {"type": "farm", "max_price_minor": 1_200_000 * C}


def test_preview_then_build_then_finished(api, land):
    path, ann = land[0]
    before = snapshot(api)
    p = ok(call(api, "POST", f"{path}/construction/preview", ann, {"type": "farm"}, None))
    assert snapshot(api) == before  # a preview changes nothing
    assert (p["price_minor"], p["payer"], p["hours"], p["ready_in_hours"]) == (
        1_200_000 * C,
        "companies",
        4,
        4,
    )
    assert p["problem"] is None and p["workers"] == 8000 and p["per_day"]["wages_minor"] == 160_000 * C
    d = ok(call(api, "POST", f"{path}/projects", ann, FARM))
    m = d["management"]
    assert m["money_minor"]["companies"] == 58_800_000 * C and m["money_minor"]["projects"] == 1_200_000 * C
    assert m["projects"][0]["id"] == d["result"] and m["projects"][0]["ready_in_hours"] == 4
    hours(api, 2)
    m = ok(api.get(f"{path}/management", headers=ann))
    assert m["projects"][0]["hours_done"] == 2 and m["projects"][0]["refund_minor"] == 600_000 * C
    hours(api, 2)
    m = ok(api.get(f"{path}/management", headers=ann))
    assert not m["projects"] and next(b for b in m["buildings"] if b["type"] == "farm")["count"] == 11
    sound(api)


def test_every_command_repeated_has_one_effect(api, land):
    path, ann = land[0]
    project = ok(call(api, "POST", f"{path}/projects", ann, FARM))["result"]
    food = {"resource": "food", "lots": 5, "max_total_minor": 13_128 * C}
    todo = [
        ("POST", "projects", FARM),
        ("POST", f"projects/{project}/cancel", None),
        ("PUT", "staffing/farm", {"percent": 50}),
        ("PUT", "policies/income_tax", {"percent": 20}),
        ("POST", "purchases", food),
        ("POST", "purchases", food | {"payer": "treasury", "credit": True}),
    ]
    for n, (method, route, body) in enumerate(todo):
        first = ok(call(api, method, f"{path}/{route}", ann, body, f"repeated-{n}"))
        state = snapshot(api)
        for _ in range(3):
            assert ok(call(api, method, f"{path}/{route}", ann, body, f"repeated-{n}")) == first
        assert snapshot(api) == state
    # The same key for a different request is an error, not a silent success.
    assert code(call(api, "PUT", f"{path}/staffing/farm", ann, {"percent": 60}, "repeated-2")) == (
        409,
        "CONFLICT",
    )
    sound(api)


def test_twenty_simultaneous_copies_build_once(api, land):
    path, ann = land[0]
    with ThreadPoolExecutor(20) as pool:
        replies = list(pool.map(lambda _: call(api, "POST", f"{path}/projects", ann, FARM), range(20)))
    assert len({ok(r)["result"] for r in replies}) == 1
    assert len(api.sql("SELECT FROM projects")) == 1
    sound(api)


def test_nobody_can_see_or_command_another_country(api, land):
    path, _ = land[0]
    _, bob = land[1]
    before = snapshot(api)
    routes = [
        ("GET", "management", None),
        ("GET", "ledger", None),
        ("POST", "construction/preview", {"type": "farm"}),
        ("POST", "projects", FARM),
        ("POST", "projects/1/cancel", None),
        ("PUT", "staffing/farm", {"percent": 0}),
        ("PUT", "policies/income_tax", {"percent": 25}),
        ("POST", "policies/income_tax/preview", {"percent": 25}),
        ("POST", "purchases/preview", {"resource": "food", "lots": 1}),
        ("POST", "purchases", {"resource": "food", "lots": 1, "max_total_minor": 10**9}),
    ]
    for method, route, body in routes:
        assert code(call(api, method, f"{path}/{route}", bob, body)) == (403, "FORBIDDEN"), route
        assert code(call(api, method, f"{path}/{route}", {}, body)) == (401, "AUTHENTICATION_REQUIRED"), route
    assert snapshot(api) == before
    # Bob's own country cannot reach Ann's project either.
    project = ok(call(api, "POST", f"{path}/projects", land[0][1], FARM))["result"]
    assert code(call(api, "POST", f"{land[1][0]}/projects/{project}/cancel", bob))[1] == "CONFLICT"


def test_a_changed_price_is_refused_and_not_charged(api, land):
    path, ann = land[0]
    before = snapshot(api)
    r = call(api, "POST", f"{path}/projects", ann, FARM | {"max_price_minor": FARM["max_price_minor"] - 1})
    assert code(r) == (409, "STALE_PREVIEW")
    r = call(
        api, "POST", f"{path}/purchases", ann, {"resource": "food", "lots": 1, "max_total_minor": 2600 * C}
    )
    assert code(r) == (409, "STALE_PREVIEW")
    assert snapshot(api) == before


@pytest.mark.parametrize(
    "method, route, body, expected, words",
    [
        ("POST", "projects", {"type": "palace", "max_price_minor": 1}, "UNKNOWN_BUILDING", ""),
        ("POST", "projects", {"type": "quarry", "max_price_minor": 10**12}, "RULE_FORBIDDEN", "stage 2"),
        (
            "POST",
            "projects",
            {"type": "farm", "from_level": 0, "max_price_minor": 10**12},
            "RULE_FORBIDDEN",
            "stage 3",
        ),
        ("PUT", "policies/income_tax", {"percent": 26}, "OVER_CAP", ""),
        ("PUT", "policies/income_tax", {"percent": -1}, "INVALID_REQUEST", ""),
        ("PUT", "staffing/farm", {"percent": 101}, "INVALID_REQUEST", ""),
        ("PUT", "staffing/palace", {"percent": 10}, "UNKNOWN_BUILDING", ""),
        (
            "POST",
            "purchases",
            {"resource": "stone", "lots": 81, "max_total_minor": 10**12},
            "OVER_CAP",
            "share",
        ),
        (
            "POST",
            "purchases",
            {"resource": "gold", "lots": 1, "max_total_minor": 10**12},
            "RULE_FORBIDDEN",
            "",
        ),
        ("POST", "purchases", {"resource": "food", "lots": -1, "max_total_minor": 1}, "INVALID_REQUEST", ""),
    ],
)
def test_refusals(api, land, method, route, body, expected, words):
    path, ann = land[0]
    before = snapshot(api)
    r = call(api, method, f"{path}/{route}", ann, body)
    assert r.json()["error"]["code"] == expected and words in r.json()["error"]["message"], r.text
    assert 400 <= r.status_code < 500 and snapshot(api) == before


def test_preview_names_the_problem_in_words(api, land):
    path, ann = land[0]
    many = {"type": "farm", "max_price_minor": 10**12}
    for n in range(9):  # nine farms use 36 of the 40 lots of machinery
        ok(call(api, "POST", f"{path}/projects", ann, many, f"farm-{n}-long"))
    p = ok(call(api, "POST", f"{path}/construction/preview", ann, {"type": "renewable_power"}, None))
    assert p["problem"] == {
        "code": "INSUFFICIENT_STOCK",
        "message": "There is not enough machinery in storage.",
    }


def test_a_crash_at_any_step_of_a_command_leaves_nothing(api, land):
    path, _ = land[0]
    country, user = UUID(path.split("/")[1]), api.sql("SELECT owner_id FROM charters WHERE slot = 0")[0][0]
    before = snapshot(api)

    async def attempt(step):
        conn = await asyncpg.connect(api.database_url)
        try:
            await commands.execute(
                Failing(conn, step), user, country, "crash-key", "build", {"type": "farm"}, 10**12
            )
            return True
        except ConnectionError:
            return False
        finally:
            conn.terminate()

    steps = 0
    while not asyncio.run(attempt(steps)):
        assert snapshot(api) == before, f"step {steps} left something behind"
        steps += 1
        assert steps < 100
    assert steps > 10 and len(api.sql("SELECT FROM projects")) == 1
    sound(api)


def test_a_paused_planet_sells_nothing(api, land):
    path, ann = land[0]
    api.sql("UPDATE planets SET started_at = started_at - interval '8 hours'")
    r = call(api, "POST", f"{path}/purchases", ann, {"resource": "food", "lots": 1, "max_total_minor": 10**9})
    assert code(r)[1] == "MARKET_PAUSED"
    ok(call(api, "PUT", f"{path}/staffing/farm", ann, {"percent": 80}))


def test_the_ledger_of_each_account_adds_up_every_day(api, land):
    path, ann = land[0]
    ok(call(api, "POST", f"{path}/projects", ann, {"type": "clinic", "max_price_minor": 10**12}, "clinic-1"))
    food = {"resource": "food", "lots": 100, "max_total_minor": 10**12}
    ok(call(api, "POST", f"{path}/purchases", ann, food, "food-1-long"))
    hours(api, 24)  # to midnight exactly, where the next purchase belongs to the new day
    ok(call(api, "POST", f"{path}/purchases", ann, food, "food-2-long"))
    hours(api, 30)
    out = ok(api.get(f"{path}/ledger", headers=ann))
    days = {d["day"]: d for d in api.sql("SELECT * FROM country_days WHERE country_id = 'c000'")}
    assert out["today"] == 3 and len(days) == 2
    for account, column in (("treasury", "gov"), ("companies", "firm"), ("households", "home")):
        table = out["accounts"][account]
        assert [d["day"] for d in table] == [3, 2, 1] and table[-1]["opening_minor"] == 0
        for d in table:
            assert d["opening_minor"] + sum(x["minor"] for x in d["lines"]) == d["closing_minor"]
            if d["day"] in days:
                assert d["closing_minor"] == days[d["day"]][column], (account, d["day"])
    spent = [x["minor"] for x in out["accounts"]["companies"][1]["lines"] if x["for"] == "order escrow"]
    assert spent == [-(255_000 + 2_550 + 5_000) * C]


def test_a_player_chooses_the_plot(api, land):
    path, ann = land[0]
    m = ok(api.get(f"{path}/management", headers=ann))
    assert len(m["on_plots"]) == 57 and len(m["plot_places"]) == 100
    p = ok(call(api, "POST", f"{path}/construction/preview", ann, {"type": "farm", "plot": 5}, None))
    assert p["problem"]["message"] == "That plot is already in use."
    assert code(call(api, "POST", f"{path}/projects", ann, FARM | {"plot": 5})) == (409, "CONFLICT")
    d = ok(call(api, "POST", f"{path}/projects", ann, FARM | {"plot": 80}, "plot-80-long"))
    spot = {"plot": 80, "type": "farm", "level": -1, "project": d["result"]}
    assert spot in d["management"]["on_plots"]
    hours(api, 4)
    m = ok(api.get(f"{path}/management", headers=ann))
    assert spot | {"level": 0, "project": None} in m["on_plots"]
    sound(api)


def test_a_country_from_before_plots_gets_them(api, land):
    path, ann = land[0]
    ok(call(api, "POST", f"{path}/projects", ann, FARM))
    api.sql("UPDATE countries SET plots = '{}'")
    m = ok(call(api, "POST", f"{path}/projects", ann, FARM, "command-2"))["management"]
    assert len(m["on_plots"]) == 59 and sum(p["project"] is not None for p in m["on_plots"]) == 2
    hours(api, 5)
    sound(api)


def test_tax_preview_matches_what_is_collected(api, land):
    path, ann = land[0]
    p = ok(call(api, "POST", f"{path}/policies/income_tax/preview", ann, {"percent": 20}, None))
    assert abs(p["tax_now_minor"] * 20 - p["tax_then_minor"] * 12) < 20
    m = ok(call(api, "PUT", f"{path}/policies/income_tax", ann, {"percent": 20}))["management"]
    assert m["policies"]["income_tax"] == {"percent": 12, "next_percent": 20, "max_percent": 25}
    hours(api, 48)
    lines = ok(api.get(f"{path}/ledger", headers=ann))["accounts"]["treasury"][1]["lines"]
    got = next(x["minor"] for x in lines if x["for"] == "income tax")
    assert abs(got - p["tax_then_minor"]) < p["tax_then_minor"] / 1000


def test_shortages_name_their_cause():
    w = world()
    c = w.countries["c0"]
    assert describe(w, c)["warnings"] == []
    c.bld["steel_mill"] = [1, 0, 0]
    w.goods.remove("c0:firm", "iron_ore", 100 * LOT, "test")
    w.goods.remove("c0:firm", "medicine", 145 * LOT, "test")
    w.goods.remove("c0:firm", "food", 2500 * LOT, "test")
    c.target["farm"] = 0
    d = describe(w, c)
    assert [(x["level"], x["text"], x["screen"]) for x in d["warnings"]] == [
        ("critical", "Food runs out in 0.5 days. Farm: You set staffing to 0%.", "production"),
        ("warning", "Steel mill: standing still. There is no iron ore.", "stock"),
        ("warning", "Fuel runs out in 5.0 days. Your country does not make any.", "stock"),
        ("warning", "Medicine runs out in 2.5 days. Your country does not make any.", "stock"),
    ]
    farm = next(b for b in d["buildings"] if b["type"] == "farm")
    assert farm["limits"][0]["text"] == "You set staffing to 0%." and farm["outputs_lots"]["food"] == 0


def test_reading_never_changes_the_shared_planet(api, land):
    """Screens share one loaded planet per version, so looking must leave it exactly as it was."""
    from app.services import management

    path, ann = land[0]
    ok(call(api, "POST", f"{path}/projects", ann, FARM))
    first = ok(api.get(f"{path}/management", headers=ann))
    world = management._loaded[UUID(api.planet)][1]
    before = world.state_hash
    other, bob = land[1]
    ok(api.get(f"{other}/management", headers=bob))
    ok(call(api, "POST", f"{path}/construction/preview", ann, {"type": "farm"}, None))
    assert ok(api.get(f"{path}/management", headers=ann)) == first
    assert management._loaded[UUID(api.planet)][1] is world and world.state_hash == before
    hours(api, 1)
    assert ok(api.get(f"{path}/management", headers=ann))["minute"] == first["minute"] + 60
