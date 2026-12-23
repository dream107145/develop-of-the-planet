import pytest
from app.domain.errors import RuleError
from app.domain.rules import DAY, HOUR, PPM, C
from app.domain.world import KEEP_COMMANDS
from helpers import LOT, world


def sell(w, cid, lots, price, key="s", res="food"):
    return w.submit(key, cid, "order", actor="firm", res=res, side="sell", price=price, qty=lots * LOT)


def buy(w, cid, lots, price, total, key="b", res="food", **kw):
    args = dict(actor="firm", res=res, side="buy", price=price, qty=lots * LOT, max_total=total)
    return w.submit(key, cid, "order", **(args | kw))


def test_delivery_settles_exactly():
    w = world(2, journal=True)  # positions 0 and 3: four hubs, 25 minutes
    sell(w, "c0", 20, 170_000)
    buy(w, "c1", 20, 175_000, 3_600_000)
    w.check()
    s = w.shipments[0]
    assert (s.value, s.fee, s.freight, s.arrive) == (3_400_000, 34_000, 80_000, 25)
    # The unused part of the all-in limit comes back when the order fills.
    assert w.ledger["c1:firm"] == w.rules.endowment["firm"] - 3_514_000
    w.run_until(HOUR)
    w.check()
    assert not w.shipments and w.ledger["fees"] == 34_000
    assert w.countries["c1"].partners == ["c0"] and w.countries["c0"].trades == 1
    sale = [p for memo, p in w.ledger.journal if memo == "sale"]
    assert sorted(max(p.values()) for p in sale) == [40_000, 3_440_000]


def test_price_time_priority_and_partial_fill():
    w = world(3)
    sell(w, "c0", 10, 180_000)
    sell(w, "c1", 10, 170_000)
    buy(w, "c2", 15, 200_000, 4_000_000)
    assert [(t[2], t[3]) for t in w.trades] == [(170_000, 10 * LOT), (180_000, 5 * LOT)]
    assert w.orders[0].left == 5 * LOT
    w.submit("x", "c0", "cancel_order", order=w.orders[0].id)
    w.check()
    assert w.goods.reserved["c0:firm"]["food"] == 0


def test_all_in_limit_blocks_expensive_delivery():
    w = world(2)
    sell(w, "c0", 20, 170_000)
    buy(w, "c1", 20, 170_000, 3_400_000)  # covers goods but not fee or freight
    assert not w.shipments and len(w.orders) == 2


def test_no_self_trade_and_bad_orders():
    w = world(2)
    sell(w, "c0", 5, 90_000)
    buy(w, "c0", 5, 200_000, 2_000_000)
    assert not w.shipments
    with pytest.raises(RuleError, match="RULE_FORBIDDEN"):
        buy(w, "c1", 1, 100, 100, res="water")
    with pytest.raises(RuleError, match="RULE_FORBIDDEN"):
        buy(w, "c1", 1, 100, 100, res="land_equipment")
    with pytest.raises(RuleError, match="INSUFFICIENT_FUNDS"):
        buy(w, "c1", 1, 170_000, 10**13)
    with pytest.raises(RuleError, match="INSUFFICIENT_STOCK"):
        sell(w, "c1", 4000, 170_000)
    with pytest.raises(RuleError, match="OVER_CAP"):
        buy(w, "c1", 10_000, 170_000, 100)
    w.check()


def test_terminal_capacity_limits_a_day():
    w = world(2)
    sell(w, "c0", 1500, 170_000)
    buy(w, "c1", 1500, 170_000, 300_000_000)
    assert w.shipments[0].qty == 1000 * LOT


def test_lost_cargo_refunds_the_buyer():
    w = world(2)
    w.loss_ppm = PPM
    sell(w, "c0", 20, 170_000)
    buy(w, "c1", 20, 170_000, 3_600_000)
    w.run_until(HOUR)
    w.check()
    assert w.goods.sinks["food"]["lost"] == 20 * LOT
    assert w.ledger["fees"] == 0 and w.countries["c1"].trades == 0


def test_expiry_returns_escrow():
    w = world(2)
    buy(w, "c1", 20, 170_000, 3_600_000)
    w.run_until(DAY)
    w.check()
    assert not w.orders and w.ledger["market"] == 0


def test_credit_buys_essentials_only_and_is_repaid():
    w = world(2)
    c = w.countries["c1"]
    sell(w, "c0", 50, 170_000)
    with pytest.raises(RuleError, match="RULE_FORBIDDEN"):
        buy(w, "c1", 5, 1_000_000, 100, res="steel", actor="gov", credit=True)
    with pytest.raises(RuleError, match="OVER_CAP"):
        buy(w, "c1", 50, 170_000, 5_000_001 * C, actor="gov", credit=True)
    treasury = w.ledger["c1:gov"]
    buy(w, "c1", 50, 170_000, 10_000_000, actor="gov", credit=True)
    w.check()
    assert w.ledger["c1:gov"] == treasury  # never becomes free cash
    assert c.debt == 8_500_000 + 85_000 + 200_000
    w.run_until(HOUR)
    assert w.goods.have("c1:gov", "food") == 50 * LOT
    w.run_until(DAY)
    w.check()
    assert c.debt == 0 and c.defaults == 0


def test_waiting_orders_match_once_the_terminal_has_room():
    w = world(3)
    for cid, busy in (("c0", 1000), ("c1", 0)):
        w.countries[cid].handled = busy * LOT
    sell(w, "c0", 20, 150_000)
    buy(w, "c1", 20, 170_000, 4_000_000)
    assert not w.shipments and len(w.orders) == 2
    w.run_until(DAY - HOUR)
    assert not w.trades
    w.orders[0].expires = w.orders[1].expires = 3 * DAY
    w.run_until(DAY + HOUR)
    w.check()
    # The seller was first, so the seller's price counts. The buyer gets the rest of the limit back.
    assert [t[1:] for t in w.trades] == [["food", 150_000, 20 * LOT]]
    assert not w.orders and w.ledger["market"] == 0


@pytest.mark.parametrize("price", [1, 84_999, 340_001])
def test_goods_cannot_be_given_away_as_a_sale(price):
    w = world(2)
    with pytest.raises(RuleError, match="INVALID_PRICE"):
        sell(w, "c0", 5, price)
    with pytest.raises(RuleError, match="INVALID_PRICE"):
        buy(w, "c1", 5, price, 10_000_000)
    sell(w, "c0", 5, 85_000, key="low")
    sell(w, "c0", 5, 340_000, key="high")


def test_a_country_has_at_most_twenty_open_orders():
    w = world(2)
    for n in range(20):
        sell(w, "c0", 1, 170_000, key=str(n))
    with pytest.raises(RuleError, match="OVER_CAP"):
        sell(w, "c0", 1, 170_000, key="one too many")
    sell(w, "c1", 1, 170_000)  # others are not affected
    w.submit("x", "c0", "cancel_order", order=w.orders[0].id)
    sell(w, "c0", 1, 170_000, key="again")


def test_memory_of_old_trades_and_commands_is_limited():
    w = world(2)
    sell(w, "c0", 5, 170_000)
    buy(w, "c1", 5, 170_000, 1_000_000)
    for n in range(KEEP_COMMANDS):
        w.submit(f"t{n}", "c0", "staffing", type="farm", target=PPM)
    assert len(w.done) == KEEP_COMMANDS and w.command_count == KEEP_COMMANDS + 2
    w.run_until(30 * DAY)
    assert len(w.trades) == 1
    w.run_until(31 * DAY)
    assert not w.trades and w.trade_count == 1
