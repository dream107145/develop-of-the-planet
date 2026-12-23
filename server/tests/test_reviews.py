"""Unusual trade is recorded, holds contract points and waits for a person (decision U5 of Stage 4)."""

import asyncio
from uuid import UUID

import asyncpg
import pytest
from app.content import load_catalog
from app.domain import review, score
from app.domain.rules import DAY, HOUR, LOT, PPM, C
from app.repositories.planet_store import PlanetStore
from app.services import reviews
from test_claims import sound
from test_commands import call, hours, land, ok  # noqa: F401
from test_score import agree, world


def trade(w, seller, buyer, lots, price, res="food"):
    n = w.last_id
    w.submit(
        f"s{n}", seller, "order", actor="firm", res=res, side="sell", price=price, qty=lots * LOT, hours=1
    )
    w.submit(
        f"b{n}",
        buyer,
        "order",
        actor="firm",
        res=res,
        side="buy",
        price=price,
        qty=lots * LOT,
        hours=1,
        max_total=2 * 10**8,
    )


def test_goods_in_a_circle_are_found():
    w = world(2)
    trade(w, "c0", "c1", 60, 1_700 * C)
    w.run_until(HOUR)
    trade(w, "c1", "c0", 60, 1_700 * C)
    w.run_until(DAY)
    [x] = w.reviews
    assert (x.a, x.b, x.kind, x.value, x.status) == ("c0", "c1", "circle", 102_000 * C, "open")
    assert all(any(e["kind"] == "review" for e in c.events) for c in w.countries.values())


@pytest.mark.parametrize("price, found", [(850 * C, True), (3_400 * C, True), (1_600 * C, False)])
def test_value_given_away_is_found_and_ordinary_bargains_are_not(price, found):
    w = world(2)
    for day in range(3):
        trade(w, "c0", "c1", 300, price)  # half price: 255,000 C given away a day
        w.run_until((day + 1) * DAY)
    assert [x.kind for x in w.reviews] == (["gift"] if found else [])


def test_contracts_between_friends_wait_for_the_decision():
    w = world()
    for a, b in (("c0", "c1"), ("c1", "c0"), ("c0", "c2"), ("c0", "c3")):
        agree(w, a, b, 40 * LOT)
    w.run_until(4 * DAY)
    [x] = w.reviews
    c = w.countries["c0"]
    assert (x.a, x.b, x.kind) == ("c0", "c1", "circle") and len(c.pacts) == 3
    money = dict(w.ledger.balances)
    assert score.contract_part(w, c) == PPM * 2 // 3
    review.decide(w, x.id, fine=False)
    assert score.contract_part(w, c) == PPM * 2 // 3
    review.decide(w, x.id, fine=True)
    assert score.contract_part(w, c) == PPM and dict(w.ledger.balances) == money
    w.run_until(6 * DAY)
    assert len(w.reviews) == 1  # what was cleared is not raised again


def test_trade_with_computer_run_countries_is_not_recorded():
    w = world(2)
    w.countries["c1"].computer = {"strategy": "passive", "ask": {}, "stocked": {}}
    trade(w, "c0", "c1", 300, 850 * C)
    assert w.trade_count == 1 and not w.deals


def test_the_owner_reads_and_decides_a_case(api, land):  # noqa: F811
    (a, ann), (b, bob) = land
    for n, (x, y) in enumerate((((a, ann), (b, bob)), ((b, bob), (a, ann)))):
        order = {"resource": "food", "lots": 60, "price_minor": 1_700 * C}
        ok(call(api, "POST", f"{x[0]}/orders", x[1], order | {"side": "sell"}, f"sell-{n}-long"))
        buy = order | {"side": "buy", "max_total_minor": 10**9}
        ok(call(api, "POST", f"{y[0]}/orders", y[1], buy, f"buy-{n}-long"))
        hours(api, 1)
    hours(api, 23)

    async def go():
        conn = await asyncpg.connect(api.database_url)
        lines = await reviews.listing(conn)
        await reviews.decide(conn, lines[0].split()[0], True)
        saved = (await PlanetStore.load(conn, UUID(api.planet), load_catalog())).world
        out = lines, await reviews.listing(conn), saved
        await conn.close()
        return out

    lines, after, w = asyncio.run(go())
    assert "Land 0" in lines[0] and "back and forth, 102,000 C. Status: open" in lines[0]
    assert len(lines) == 3 and "sold 60 lots of food at 1,700 C (market)" in lines[1] and after == []
    assert len(w.deals) == w.deal_count == 2 and w.reviews[0].status == "fine"
    texts = [m["text"] for m in ok(api.get(f"{a}/management", headers=ann))["messages"]]
    assert any("Contracts count again" in t for t in texts) and any("Nothing is taken" in t for t in texts)
    sound(api)
