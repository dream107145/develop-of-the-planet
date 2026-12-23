import pytest
from app.domain.errors import RuleError
from app.domain.rules import DAY, HOUR, LOT, C
from helpers import give, world


def test_purchase_settles_exactly_and_counts_as_a_trade():
    w = world(slots=48)
    c, firm = w.countries["c0"], w.ledger["c0:firm"]
    reserve, stock = w.ledger["reserve"], w.goods.have("reserve", "stone")
    w.submit("k", "c0", "purchase", res="stone", qty=10 * LOT)
    w.check()
    # 10 lots at 800 C x 1.5, 1% fee, 10 C per lot and hub over 5 hubs
    assert firm - w.ledger["c0:firm"] == (12_000 + 120 + 500) * C
    assert w.goods.have("c0:firm", "stone") == 800 * LOT
    w.run_until(HOUR)
    w.check()
    assert w.goods.have("c0:firm", "stone") == 810 * LOT
    assert w.goods.have("reserve", "stone") == stock - 10 * LOT
    assert w.ledger["reserve"] - reserve == 12_250 * C  # the goods and half the freight
    assert c.trades == 1 and c.incoming == 0


@pytest.mark.parametrize("res, lots", [("food", 300), ("stone", 80), ("timber", 50), ("medicine", 15)])
def test_every_country_has_the_same_share_once(res, lots):
    w = world(2, slots=48)
    w.submit("a", "c0", "purchase", res=res, qty=(lots - 1) * LOT)
    with pytest.raises(RuleError, match="share"):
        w.submit("b", "c0", "purchase", res=res, qty=LOT + 1)
    w.submit("c", "c0", "purchase", res=res, qty=LOT)
    w.submit("d", "c1", "purchase", res=res, qty=lots * LOT)
    w.run_until(3 * DAY)
    with pytest.raises(RuleError, match="share"):  # the share does not refill
        w.submit("e", "c0", "purchase", res=res, qty=1)
    w.check()


def test_all_shares_together_empty_the_reserve_exactly():
    w = world(6)
    for res, qty in w.rules.starter_goods.items():
        for n in range(6):
            w.submit(res, f"c{n}", "purchase", res=res, qty=qty // 10)
        assert w.goods.have("reserve", res) == 0
    w.run_until(DAY)
    w.check()


@pytest.mark.parametrize("qty", [1, 7, 333, 1001])
def test_tiny_amounts_settle(qty):
    w = world(slots=48)
    w.submit("k", "c0", "purchase", res="food", qty=qty)
    w.run_until(HOUR)
    w.check()


@pytest.mark.parametrize(
    "args, code",
    [
        ({"res": "power", "qty": LOT}, "RULE_FORBIDDEN"),
        ({"res": "consumer_goods", "qty": LOT}, "RULE_FORBIDDEN"),
        ({"res": "food", "qty": 0}, "INVALID_UNIT"),
        ({"res": "food", "qty": -5}, "INVALID_UNIT"),
        ({"res": "food", "qty": LOT, "actor": "home"}, "RULE_FORBIDDEN"),
        ({"res": "food", "qty": LOT, "credit": True}, "RULE_FORBIDDEN"),
        ({"res": "stone", "qty": LOT, "actor": "gov", "credit": True}, "RULE_FORBIDDEN"),
        ({"res": "food", "qty": 301 * LOT}, "OVER_CAP"),
    ],
)
def test_refusals_change_nothing(args, code):
    w = world(slots=48)
    before = w.state_hash
    with pytest.raises(RuleError, match=code):
        w.submit("k", "c0", "purchase", **args)
    assert w.state_hash == before


def test_full_warehouses_and_empty_pockets_refuse_a_purchase():
    w = world(slots=48)
    give(w, "c0", "timber", 9655)
    with pytest.raises(RuleError, match="storage"):
        w.submit("k", "c0", "purchase", res="stone", qty=10 * LOT)
    w = world(slots=48)
    w.ledger.move("test", "c0:firm", "c0:gov", w.ledger["c0:firm"])
    with pytest.raises(RuleError):
        w.submit("k", "c0", "purchase", res="stone", qty=10 * LOT)
    w.check()


def test_credit_brings_food_to_a_bankrupt_treasury():
    w = world(slots=48)
    c = w.countries["c0"]
    w.ledger.move("test", "c0:gov", "c0:home", w.ledger["c0:gov"])
    w.submit("k", "c0", "purchase", res="food", qty=100 * LOT, actor="gov", credit=True)
    assert c.debt == (255_000 + 2_550 + 5_000) * C and w.ledger["c0:gov"] == 0
    w.run_until(HOUR)
    w.check()
    assert c.debt > 0 and w.goods.have("c0:gov", "food") > 0
