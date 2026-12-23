"""Supply contracts (doc 02 section 8, decision T3): exact payments, and misses that cost only the deposit."""

import pytest
from app.domain.errors import RuleError
from app.domain.rules import DAY, HOUR, LOT, C
from helpers import world

VALUE = 100 * 1_700 * C  # 100 lots of food a day
FEE, FREIGHT = VALUE // 100, 100 * 4 * 10 * C  # four hubs apart
TOTAL = VALUE + FEE + FREIGHT


def pair(days=5, **terms):
    w = world(2)
    for c in w.countries.values():
        c.stage = 2
    args = {
        "partner": "c1",
        "side": "sell",
        "res": "food",
        "qty": 100 * LOT,
        "price": 1_700 * C,
        "days": days,
    }
    k = w.submit("offer", "c0", "contract_offer", **(args | terms))
    return w, k


def firm(w, cid):
    return w.ledger[f"{cid}:firm"]


def test_offer_costs_nothing_and_acceptance_takes_deposits_and_the_first_payment():
    w, k = pair()
    start = firm(w, "c0")
    assert w.ledger["contracts"] == 0
    w.submit("yes", "c1", "contract_accept", contract=k)
    assert firm(w, "c0") == start - VALUE // 2  # 10% of five deliveries
    assert firm(w, "c1") == start - VALUE // 2 - TOTAL
    w.check()


def test_every_delivery_pays_exactly_and_the_deposits_come_back():
    w, k = pair()
    w.submit("yes", "c1", "contract_accept", contract=k)
    w.run_until(DAY - HOUR)
    assert not w.shipments and w.countries["c0"].contracts_due == 0
    w.run_until(6 * DAY)
    w.check()
    a, b = w.countries.values()
    assert not w.contracts and w.ledger["contracts"] == 0 and w.ledger["fees"] == 5 * FEE
    assert (a.contracts_due, a.contracts_met, b.contracts_met) == (5, 5, 5)
    assert sum(e["qty"] for e in b.events if e["kind"] == "arrived") == 500 * LOT
    assert sum(e["money"] for e in a.events if e["kind"] == "sold") == 5 * (VALUE + FREIGHT // 2)
    assert [e["kind"] for e in b.events][:1] == ["offer"] and "finished" in [e["kind"] for e in a.events]


def test_a_seller_without_goods_pays_from_the_deposit_and_three_misses_end_it():
    w, k = pair()
    w.submit("yes", "c1", "contract_accept", contract=k)
    w.goods.remove("c0:firm", "food", w.goods.have("c0:firm", "food"), "test")
    w.countries["c0"].target["farm"] = 0
    buyer = w.ledger["contracts"]
    w.run_until(DAY)
    w.check()
    assert w.contracts[0].missed == 1 and w.contracts[0].seller_deposit == VALUE // 2 - VALUE // 10
    assert w.ledger["contracts"] == buyer - VALUE // 10  # only the penalty left; the payment waits
    w.run_until(3 * DAY)
    w.check()
    assert not w.contracts and w.ledger["contracts"] == 0
    a, b = w.countries.values()
    assert (a.contracts_due, a.contracts_met) == (3, 0) and (b.contracts_due, b.contracts_met) == (3, 3)
    assert sum(e["money"] for e in b.events if e["kind"] == "missed") == 3 * VALUE // 10


def test_a_buyer_without_money_is_at_fault():
    w, k = pair()
    w.submit("yes", "c1", "contract_accept", contract=k)
    w.ledger.move("test", "c1:firm", "reserve", firm(w, "c1"))
    w.run_until(DAY)  # the first delivery was paid in advance
    assert w.contracts[0].delivered == 1 and w.contracts[0].funded == 0
    w.ledger.move("test", "c1:firm", "reserve", firm(w, "c1"))
    w.run_until(DAY + HOUR)
    w.ledger.move("test", "c1:firm", "reserve", firm(w, "c1"))
    w.run_until(2 * DAY)
    w.check()
    assert w.contracts[0].missed == 1 and w.contracts[0].buyer_deposit == VALUE // 2 - VALUE // 10


@pytest.mark.parametrize("who", ["c0", "c1"])
def test_leaving_early_costs_the_three_misses_that_would_end_it(who):
    w, k = pair()
    before = {c: firm(w, c) for c in w.countries}
    w.submit("yes", "c1", "contract_accept", contract=k)
    w.submit("no", who, "contract_end", contract=k)
    w.check()
    other = "c1" if who == "c0" else "c0"
    assert firm(w, who) == before[who] - 3 * VALUE // 10 and firm(w, other) == before[other] + 3 * VALUE // 10
    assert not w.contracts


def test_offers_can_be_declined_withdrawn_or_ignored():
    for who, news in (("c1", "declined"), ("c0", None), (None, "ignored")):
        w, k = pair()
        if who:
            w.submit("no", who, "contract_end", contract=k)
        else:
            w.run_until(3 * DAY)
        assert not w.contracts
        assert (news in [e["kind"] for e in w.countries["c0"].events]) == bool(news)
        w.check()


@pytest.mark.parametrize(
    "terms, code",
    [
        ({"price": 849 * C}, "INVALID_PRICE"),
        ({"price": 3_401 * C}, "INVALID_PRICE"),
        ({"days": 31}, "INVALID_UNIT"),
        ({"days": 1}, "INVALID_UNIT"),
        ({"qty": 0}, "INVALID_UNIT"),
        ({"partner": "c0"}, "RULE_FORBIDDEN"),
        ({"partner": "reserve"}, "RULE_FORBIDDEN"),
        ({"res": "water"}, "RULE_FORBIDDEN"),
    ],
)
def test_bad_terms_are_refused(terms, code):
    with pytest.raises(RuleError, match=code):
        pair(**terms)


def test_who_may_accept():
    w, k = pair()
    with pytest.raises(RuleError, match="CONFLICT"):
        w.submit("own", "c0", "contract_accept", contract=k)
    w.countries["c1"].stage = 1
    with pytest.raises(RuleError, match="RULE_FORBIDDEN"):
        w.submit("early", "c1", "contract_accept", contract=k)
    w.countries["c1"].stage = 2
    w.ledger.move("test", "c1:firm", "reserve", firm(w, "c1"))
    with pytest.raises(RuleError, match="INSUFFICIENT_FUNDS"):
        w.submit("poor", "c1", "contract_accept", contract=k)
    w.check()
    w.submit("rich", "c1", "contract_accept", contract=k, actor="gov")  # the buyer chooses who pays
    assert w.contracts[0].actor == "gov"
    with pytest.raises(RuleError, match="CONFLICT"):
        w.submit("twice", "c1", "contract_accept", contract=k)


def test_a_country_has_at_most_twenty_contracts_and_offers():
    w, _ = pair()
    args = {"partner": "c1", "side": "buy", "res": "food", "qty": LOT, "price": 1_700 * C, "days": 2}
    for n in range(19):
        w.submit(str(n), "c0", "contract_offer", **args)
    with pytest.raises(RuleError, match="OVER_CAP"):
        w.submit("more", "c0", "contract_offer", **args)


def test_a_stopped_planet_continues_a_contract_exactly():
    a, k = pair()
    a.submit("yes", "c1", "contract_accept", contract=k)
    a.run_until(30 * HOUR)
    b = type(a).loads(a.dumps(), a.rules, a.catalog)
    for w in (a, b):
        w.run_until(6 * DAY)
        w.check()
    assert a.state_hash == b.state_hash
