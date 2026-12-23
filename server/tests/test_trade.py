"""Trade between countries through the server (Stage 3 plan, H2)."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import asyncpg
import pytest
from app.content import load_catalog
from app.domain.rules import C
from app.repositories import planets
from app.repositories.planet_store import PlanetStore
from app.services import commands
from test_claims import claim, sound
from test_commands import call, code, hours, land, ok  # noqa: F401
from test_planet_store import Failing

SELL = {"resource": "food", "side": "sell", "lots": 20, "price_minor": 1_700 * C}
BUY = {"resource": "food", "side": "buy", "lots": 20, "price_minor": 1_750 * C, "max_total_minor": 40_000 * C}


def good(view, res="food"):
    return next(g for g in view["goods"] if g["resource"] == res)


def money(api, account):
    return api.sql("SELECT balance FROM accounts WHERE name = $1", account)[0][0]


def test_a_purchase_is_previewed_delivered_and_paid_exactly(api, land):  # noqa: F811
    (seller, ann), (buyer, bob) = land
    ok(call(api, "POST", f"{seller}/orders", ann, SELL))
    view = ok(api.get(f"{buyer}/trade", headers=bob))
    hubs = good(view)["sell"][0]["hubs"]
    fee, freight = 340 * C, 20 * 10 * C * hubs
    assert good(view)["sell"][0]["all_in_minor"] == 1_717 * C + 10 * C * hubs

    p = ok(call(api, "POST", f"{buyer}/orders/preview", bob, BUY, None))
    assert p["problem"] is None and p["at_once_lots"] == 20 and p["waits_lots"] == 0
    assert (p["goods_minor"], p["fee_minor"], p["freight_minor"]) == (34_000 * C, fee, freight)
    assert p["average_price_minor"] == 1_700 * C and p["total_minor"] == 34_000 * C + fee + freight
    assert not api.sql("SELECT FROM shipments")  # looking buys nothing

    before = money(api, "c001:firm")
    ok(call(api, "POST", f"{buyer}/orders", bob, BUY))
    assert before - money(api, "c001:firm") == p["total_minor"]
    mine, theirs = (
        ok(api.get(f"{x}/trade", headers=h))["shipments"][0] for x, h in ((buyer, bob), (seller, ann))
    )
    assert mine["incoming"] and mine["partner"]["name"] == "Land 0" and mine["hubs"] == hubs
    assert not theirs["incoming"] and theirs["partner"]["name"] == "Land 1"
    hours(api, 1)
    sound(api)
    assert money(api, "fees") == fee
    news = [ok(api.get(f"{x}/management", headers=h))["messages"][0]["text"] for x, h in land]
    assert (
        news[0]
        == f"20 lots of food reached Land 1. Your companies received {34_000 + freight // C // 2:,} C."
    )
    assert news[1] == f"20 lots of food arrived from Land 0, for {34_340 + freight // C:,} C in all."


def test_partial_fill_then_cancel_returns_the_rest(api, land):  # noqa: F811
    (seller, ann), (buyer, bob) = land
    ok(call(api, "POST", f"{seller}/orders", ann, SELL))
    before = money(api, "c001:firm")
    ok(call(api, "POST", f"{buyer}/orders", bob, BUY | {"lots": 50, "max_total_minor": 100_000 * C}))
    view = ok(api.get(f"{buyer}/trade", headers=bob))
    order = view["orders"][0]
    assert (order["lots"], order["left_lots"]) == (50, 30)
    assert good(view)["buy"][0]["lots"] == 30 and good(view)["buy"][0]["mine"]
    # Nobody else can cancel it, and a second cancel changes nothing.
    assert code(call(api, "POST", f"{seller}/orders/{order['id']}/cancel", ann))[1] == "CONFLICT"
    for _ in range(2):
        ok(call(api, "POST", f"{buyer}/orders/{order['id']}/cancel", bob, key="cancel-it"))
    s = api.sql("SELECT value + fee + freight AS total FROM shipments")
    assert len(s) == 1 and before - money(api, "c001:firm") == s[0]["total"]
    sound(api)


def test_a_repeated_order_counts_once(api, land):  # noqa: F811
    path, ann = land[0]
    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(lambda _: call(api, "POST", f"{path}/orders", ann, SELL), range(8)))
    assert {r.status_code for r in replies} == {201} and len(api.sql("SELECT FROM orders")) == 1
    assert code(call(api, "POST", f"{path}/orders", ann, SELL | {"lots": 5}))[1] == "CONFLICT"


def test_forty_eight_players_trade_at_once(api, make_planet, make_players):
    planet, players = make_planet(48), make_players(48)
    with ThreadPoolExecutor(8) as pool:
        claims = list(
            pool.map(lambda n: claim(api, planet, n, players[n], country_name=f"Land {n}"), range(48))
        )
        paths = [f"countries/{r.json()['country']['id']}" for r in claims]

        def order(n):
            body = (SELL if n % 2 else BUY) | {"lots": 5 + n % 7, "price_minor": (1_600 + n * 5) * C}
            return call(api, "POST", f"{paths[n]}/orders", players[n], body)

        replies = list(pool.map(order, range(48)))
    assert {r.status_code for r in replies} == {201}
    sound(api)
    placed = {s: sum(5 + n % 7 for n in range(48) if bool(n % 2) == (s == "sell")) for s in ("buy", "sell")}
    shipped = api.sql("SELECT coalesce(sum(qty), 0)::int AS q FROM shipments")[0]["q"]
    waiting = {
        r["side"]: r["q"] for r in api.sql('SELECT side, sum("left")::int AS q FROM orders GROUP BY side')
    }
    assert shipped > 0
    for side, lots in placed.items():
        assert shipped + waiting.get(side, 0) == lots * 1000


@pytest.mark.parametrize(
    "change, expected, words",
    [
        ({"price_minor": 1}, "INVALID_PRICE", "between 850 and 3,400 C"),
        ({"lots": 90_000}, "INSUFFICIENT_STOCK", "not enough food in storage"),
        ({"resource": "water"}, "RULE_FORBIDDEN", "not tradable"),
        ({"resource": "nonsense"}, "RULE_FORBIDDEN", "not tradable"),
        ({"side": "buy", "max_total_minor": 0}, "INVALID_PRICE", "highest total"),
        ({"side": "buy", "lots": 90_000, "max_total_minor": 10**12}, "OVER_CAP", "room in storage"),
    ],
)
def test_refusals_say_why(api, land, change, expected, words):  # noqa: F811
    path, ann = land[0]
    r = call(api, "POST", f"{path}/orders", ann, SELL | change)
    assert code(r)[1] == expected and words in r.json()["error"]["message"]
    assert not api.sql("SELECT FROM orders")


def test_only_the_president_sees_orders_and_the_book_names_nobody(api, land):  # noqa: F811
    (seller, ann), (buyer, bob) = land
    ok(call(api, "POST", f"{seller}/orders", ann, SELL))
    assert code(api.get(f"{seller}/trade", headers=bob)) == (403, "FORBIDDEN")
    assert code(call(api, "POST", f"{seller}/orders", bob, SELL)) == (403, "FORBIDDEN")
    assert api.get(f"{seller}/trade").status_code == 401
    view = ok(api.get(f"{buyer}/trade", headers=bob))
    assert view["orders"] == [] and "Land 0" not in str(view["goods"]) and "c000" not in str(view)


def test_no_trade_while_the_planet_catches_up(api, land):  # noqa: F811
    path, ann = land[0]
    api.sql("UPDATE planets SET started_at = started_at - interval '8 hours'")
    assert code(call(api, "POST", f"{path}/orders", ann, SELL))[1] == "MARKET_PAUSED"


def test_a_crash_at_any_step_of_an_order_leaves_nothing(api, land):  # noqa: F811
    (seller, ann), (buyer, _) = land
    ok(call(api, "POST", f"{seller}/orders", ann, SELL))
    country, user = UUID(buyer.split("/")[1]), api.sql("SELECT owner_id FROM charters WHERE slot = 1")[0][0]
    tables = "accounts inventories orders shipments trades countries country_commands".split()

    def snapshot():
        return {t: api.sql(f"SELECT * FROM {t} ORDER BY 1, 2, 3") for t in tables}

    before = snapshot()
    args = {
        "actor": "firm",
        "res": "food",
        "side": "buy",
        "price": 175_000,
        "qty": 20_000,
        "max_total": 4_000_000,
    }

    async def attempt(step):
        conn = await asyncpg.connect(api.database_url)
        try:
            await commands.execute(Failing(conn, step), user, country, "crash-key", "order", args)
            return True
        except ConnectionError:
            return False
        finally:
            conn.terminate()

    steps = 0
    while not asyncio.run(attempt(steps)):
        assert snapshot() == before, f"step {steps} left something behind"
        steps += 1
        assert steps < 100
    assert steps > 10 and len(api.sql("SELECT FROM shipments")) == 1
    sound(api)


def test_prices_have_a_history(api, land):  # noqa: F811
    (seller, ann), (buyer, bob) = land
    for n, price in enumerate((1_700, 1_870)):
        ok(call(api, "POST", f"{seller}/orders", ann, SELL | {"price_minor": price * C}, f"sell-{n}-long"))
        ok(call(api, "POST", f"{buyer}/orders", bob, BUY | {"price_minor": 1_900 * C}, f"buy-{n}-long"))
        hours(api, 24 - 12 * n)
    g = good(ok(api.get(f"{buyer}/trade", headers=bob)))
    assert [(d["day"], d["price_minor"], d["lots"]) for d in g["days"]] == [
        (1, 170_000, 20),
        (2, 187_000, 20),
    ]
    assert g["last_minor"] == 187_000 and g["change_percent"] == 10.0


def test_old_trades_stay_in_the_database_but_not_in_memory(api, land):  # noqa: F811
    from app.content import load_catalog
    from app.repositories.planet_store import PlanetStore

    (seller, ann), (buyer, bob) = land
    ok(call(api, "POST", f"{seller}/orders", ann, SELL))
    ok(call(api, "POST", f"{buyer}/orders", bob, BUY))

    async def go():
        conn = await asyncpg.connect(api.database_url)
        store = await PlanetStore.load(conn, UUID(api.planet), load_catalog())
        for _ in range(31 * 24):
            store.world.run_until(store.world.minute + 60)
            if store.world.minute % 1440 == 0:
                await store.save(conn)
        again = await PlanetStore.load(conn, UUID(api.planet), load_catalog())
        await conn.close()
        return store.world, again.world

    kept, loaded = asyncio.run(go())
    assert kept.trades == loaded.trades == [] and kept.trade_count == loaded.trade_count == 1
    assert kept.state_hash == loaded.state_hash
    assert len(api.sql("SELECT FROM trades")) == 1


TERMS = {
    "partner_slot": 1,
    "side": "sell",
    "resource": "food",
    "lots": 100,
    "price_minor": 1_700 * C,
    "days": 3,
}


@pytest.fixture
def partners(api, land):  # noqa: F811
    api.sql("UPDATE countries SET stage = 2")
    return land


def test_a_contract_from_offer_to_the_last_delivery(api, partners):
    (seller, ann), (buyer, bob) = partners
    p = ok(call(api, "POST", f"{seller}/contracts/preview", ann, TERMS, None))
    assert p["problem"] is None and p["deposit_minor"] == 51_000 * C and p["miss_minor"] == 17_000 * C
    assert not api.sql("SELECT FROM contracts")
    for _ in range(3):  # a repeated request makes one offer
        ok(call(api, "POST", f"{seller}/contracts", ann, TERMS))
    offers = ok(api.get(f"{buyer}/trade", headers=bob))["contracts"]
    assert len(offers) == 1 and not offers[0]["active"] and not offers[0]["selling"]
    news = ok(api.get(f"{buyer}/management", headers=bob))["messages"][0]
    assert news["text"] == "Land 0 offers you a contract about 100 lots of food a day."
    path = f"contracts/{offers[0]['id']}"
    assert code(call(api, "POST", f"{seller}/{path}/accept", ann, {}, "accept-own"))[1] == "CONFLICT"
    for _ in range(3):
        ok(call(api, "POST", f"{buyer}/{path}/accept", bob, {"payer": "treasury"}, "accept-it"))
    sound(api)
    hours(api, 73)
    sound(api)
    assert not api.sql("SELECT FROM contracts") and money(api, "contracts") == 0
    texts = [m["text"] for m in ok(api.get(f"{seller}/management", headers=ann))["messages"]]
    assert "Your contract with Land 1 about food is complete." in texts
    assert sum(t.startswith("100 lots of food reached Land 1") for t in texts) == 3
    partner = ok(api.get(f"{buyer}/trade", headers=bob))["countries"][0]
    assert partner["name"] == "Land 0" and partner["reliability_percent"] == 100
    # Every payment of a contract belongs to a day that still adds up.
    for account in ok(api.get(f"{buyer}/ledger", headers=bob))["accounts"].values():
        for d in account:
            assert d["opening_minor"] + sum(x["minor"] for x in d["lines"]) == d["closing_minor"]


def test_strangers_cannot_touch_a_contract(api, make_planet, make_players):
    planet, players = make_planet(3), make_players(3)
    paths = []
    for n, p in enumerate(players):
        r = claim(api, planet, n, p, country_name=f"Land {n}")
        paths.append(f"countries/{r.json()['country']['id']}")
    api.sql("UPDATE countries SET stage = 2")
    ok(call(api, "POST", f"{paths[0]}/contracts", players[0], TERMS))
    k = ok(api.get(f"{paths[1]}/trade", headers=players[1]))["contracts"][0]["id"]
    assert ok(api.get(f"{paths[2]}/trade", headers=players[2]))["contracts"] == []
    for act in ("accept", "end"):
        assert (
            code(call(api, "POST", f"{paths[2]}/contracts/{k}/{act}", players[2], {}, f"attempt-{act}"))[1]
            == "CONFLICT"
        )
        r = call(api, "POST", f"{paths[1]}/contracts/{k}/{act}", players[2], {}, f"steal-{act}")
        assert code(r) == (403, "FORBIDDEN")
    assert (
        code(
            call(api, "POST", f"{paths[0]}/contracts", players[0], TERMS | {"partner_slot": 40}, "nobody-1")
        )[0]
        == 404
    )
    ok(call(api, "POST", f"{paths[1]}/contracts/{k}/end", players[1], key="decline-1"))
    assert (
        "Land 1 declined" in ok(api.get(f"{paths[0]}/management", headers=players[0]))["messages"][0]["text"]
    )


def test_autopilot_settings_go_in_and_come_out_the_same(api, land):  # noqa: F811
    (path, ann), (other, bob) = land
    first = ok(api.get(f"{path}/autopilot", headers=ann))
    assert not first["on"] and first["rules"] == [] and first["suggestion"]["rules"]
    body = first["suggestion"] | {"plan": [{"type": "farm", "max_price_minor": 1_300_000 * C}]}
    body |= {"plan_cap_minor": 1_300_000 * C}
    for _ in range(2):
        ok(call(api, "PUT", f"{path}/autopilot", ann, body, "autopilot-1"))
    now = ok(api.get(f"{path}/autopilot", headers=ann))
    assert now["on"] and now["hours_left"] == 168 and now["pause_without_materials"]
    drop = ("spent_minor", "problem")
    assert [{k: v for k, v in r.items() if k not in drop} for r in now["rules"]] == [
        {k: v for k, v in r.items() if k not in drop} for r in body["rules"]
    ]
    hours(api, 6)
    sound(api)
    assert ok(api.get(f"{path}/management", headers=ann))["autopilot"]["plan"] == []  # the farm is built
    texts = [m["text"] for m in ok(api.get(f"{path}/management", headers=ann))["messages"]]
    assert "Autopilot: started building a farm for 1,200,000 C." in texts and "Farm finished." in texts
    assert code(call(api, "PUT", f"{path}/autopilot", bob, body, "autopilot-2")) == (403, "FORBIDDEN")
    assert code(api.get(f"{path}/autopilot", headers=bob)) == (403, "FORBIDDEN")
    bad = {"on": True, "rules": [{"kind": "buy", "resource": "food", "price_minor": 1, "low_lots": 1}]}
    r = call(api, "PUT", f"{other}/autopilot", bob, bad, "autopilot-3")
    assert code(r)[1] == "INVALID_PRICE"


def test_after_a_command_readers_see_exactly_what_was_saved(api, land):  # noqa: F811
    (seller, ann), (buyer, bob) = land
    ok(call(api, "POST", f"{seller}/orders", ann, SELL))
    ok(call(api, "POST", f"{buyer}/orders", bob, BUY))

    async def go():
        conn = await asyncpg.connect(api.database_url)
        saved = await PlanetStore.load(conn, UUID(api.planet), load_catalog())
        await conn.close()
        return saved

    saved, (version, world) = asyncio.run(go()), planets._loaded[UUID(api.planet)]
    assert version == saved.version and world.state_hash == saved.world.state_hash
