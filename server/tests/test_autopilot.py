"""The autopilot (decision T4): inside its limits, only while permitted, without powers it was not given."""

import pytest
from app.domain import autopilot
from app.domain.errors import RuleError
from app.domain.rules import DAY, HOUR, LOT, PPM, C
from helpers import give, world

BUY = {"kind": "buy", "res": "timber", "low": 100 * LOT, "high": 200 * LOT, "price": 1_000 * C}
BUY |= {"cap": 50_000 * C, "actor": "firm", "reserve": False}
SELL = {"kind": "sell", "res": "timber", "low": 300 * LOT, "price": 800 * C}


def switch(w, rules=(), on=True, pause=False, plan=(), plan_cap=0, key="auto", cid="c0"):
    settings = {"on": on, "rules": list(rules), "pause": pause, "plan": list(plan), "plan_cap": plan_cap}
    w.submit(key, cid, "autopilot", **settings)


def empty(w, cid, res):
    w.goods.remove(f"{cid}:firm", res, w.goods.have(f"{cid}:firm", res), "test")


def offer(w, price, lots=400, cid="c1", key="offer"):
    args = {"actor": "firm", "res": "timber", "side": "sell", "price": price, "qty": lots * LOT, "hours": 700}
    w.submit(key, cid, "order", **args)


def test_it_does_nothing_unless_it_is_switched_on():
    w = world(2)
    empty(w, "c0", "timber")
    offer(w, 900 * C)
    switch(w, [BUY], on=False)
    w.run_until(DAY)
    assert not w.trades


def test_it_buys_up_to_the_goal_and_not_twice():
    w = world(2)
    empty(w, "c0", "timber")
    offer(w, 900 * C)
    switch(w, [BUY | {"cap": 10**9}])
    w.run_until(5 * HOUR)
    w.check()
    assert w.goods.have("c0:firm", "timber") == 200 * LOT and len(w.trades) == 1
    assert w.countries["c0"].autopilot["rules"][0]["problem"] == ""


@pytest.mark.parametrize("price", [900 * C, 1_000 * C, 1_001 * C])
def test_it_never_pays_more_than_the_limits(price):
    w = world(2)
    empty(w, "c0", "timber")
    offer(w, price)
    switch(w, [BUY])
    start = w.ledger["c0:firm"]
    paid = {}
    before = w.trade_count
    for hour in range(1, 73):
        w.run_until(hour * HOUR)
        empty(w, "c0", "timber")  # it always wants more
        for t in w.trades[before:]:
            assert t[2] <= 1_000 * C
            hubs = 4
            cost = t[2] * t[3] // LOT * 101 // 100 + t[3] * hubs * w.rules.freight // LOT
            paid[t[0] // DAY] = paid.get(t[0] // DAY, 0) + cost
        before = w.trade_count
    w.check()
    assert bool(paid) == (price <= 1_000 * C) and all(v <= 50_000 * C for v in paid.values())
    assert w.ledger["c0:firm"] < start and w.countries["c0"].debt == 0


def test_money_from_an_order_without_a_partner_can_be_used_again():
    w = world(2)
    empty(w, "c0", "timber")
    switch(w, [BUY])
    w.run_until(HOUR)
    rule = w.countries["c0"].autopilot["rules"][0]
    assert rule["spent"] == w.orders[0].escrow > 40_000 * C and w.orders[0].price == 900 * C
    w.run_until(7 * HOUR)
    assert len(w.orders) == 1 and rule["spent"] == w.orders[0].escrow  # the old one ended, a new one waits
    w.submit("gone", "c0", "cancel_order", order=w.orders[0].id)
    assert rule["spent"] == 0
    w.check()


def test_permission_ends_after_seven_days_and_leaves_no_orders():
    w = world(2)
    empty(w, "c0", "timber")
    switch(w, [BUY])  # nobody sells, so its order waits
    w.run_until(HOUR)
    assert len(w.orders) == 1
    w.run_until(7 * DAY - HOUR)
    assert w.countries["c0"].autopilot["until"]
    w.run_until(7 * DAY)
    w.check()
    assert not w.orders and not w.countries["c0"].autopilot["until"]
    offer(w, 900 * C)
    w.run_until(8 * DAY)
    assert not w.trades and w.countries["c0"].events[-1]["kind"] == "auto_end"


def test_switching_off_takes_its_orders_back_but_not_the_players():
    w = world(2)
    empty(w, "c0", "timber")
    own = {"actor": "firm", "res": "food", "side": "sell", "price": 1_700 * C, "qty": LOT, "hours": 100}
    w.submit("own", "c0", "order", **own)
    switch(w, [BUY])
    w.run_until(HOUR)
    assert len(w.orders) == 2
    switch(w, [BUY], on=False, key="off")
    assert [o.res for o in w.orders] == ["food"]
    w.check()


def test_it_sells_only_what_is_above_the_reserve_and_never_too_cheap():
    w = world(2)
    switch(w, [SELL])  # 500 lots at the start
    w.run_until(HOUR)
    assert w.orders[0].qty == 200 * LOT and w.orders[0].price == 900 * C  # the reference price: no trades yet
    args = {"actor": "firm", "res": "timber", "side": "buy", "price": 700 * C, "qty": LOT, "max_total": 10**6}
    w.submit("low", "c1", "order", **args)
    w.run_until(DAY)
    w.check()
    assert not w.trades and w.goods.have("c0:firm", "timber") == 300 * LOT
    args |= {"price": 850 * C, "qty": 50 * LOT, "max_total": 10**8, "hours": 48}
    w.submit("fair", "c1", "order", **args)
    w.run_until(DAY + 8 * HOUR)
    assert w.trades[0][2:] == [850 * C, 50 * LOT]


def test_the_reserve_helps_only_if_allowed_and_nobody_else_sells():
    for allowed in (False, True):
        w = world(2)
        empty(w, "c0", "timber")
        switch(w, [BUY | {"reserve": allowed, "price": 1_350 * C, "cap": 10**9}])
        w.run_until(3 * HOUR)
        w.check()
        assert (w.countries["c0"].reserve_bought.get("timber", 0) == 50 * LOT) == allowed


def test_factories_without_materials_pause_and_come_back():
    w = world(1)
    c = w.countries["c0"]
    c.bld["steel_mill"] = [1, 0, 0]
    from app.domain import layout

    layout.fill(w, c)
    c.target["steel_mill"] = 800_000
    empty(w, "c0", "iron_ore")
    switch(w, pause=True)
    w.run_until(2 * HOUR)
    assert c.target["steel_mill"] == 0 and c.target.get("farm", PPM) == PPM
    give(w, "c0", "iron_ore", 100)
    w.run_until(3 * HOUR)
    assert c.target["steel_mill"] == 800_000
    empty(w, "c0", "iron_ore")
    w.run_until(4 * HOUR)
    assert c.target["steel_mill"] == 0
    # The president's own decision wins, also when the autopilot ends.
    w.submit("mine", "c0", "staffing", type="steel_mill", target=500_000)
    switch(w, on=False, key="off")
    assert c.target["steel_mill"] == 500_000


def test_the_building_plan_is_followed_in_order_within_its_limits():
    w = world(1)
    plan = [
        {"type": t, "from_level": -1, "price": p * C}
        for t, p in (("farm", 1_200_000), ("clinic", 10**7), ("farm", 1))
    ]
    switch(w, plan=plan, plan_cap=1_300_000 * C)
    c = w.countries["c0"]
    w.run_until(5 * HOUR)
    assert [p.type for p in c.projects] + ["done"] * c.completed == ["done"]
    assert c.autopilot["plan"][0]["type"] == "clinic" and "limit" in c.autopilot["plan"][0]["problem"]
    w.run_until(3 * DAY)
    w.check()
    assert c.count("farm") == 11 and c.count("clinic") == 1  # a clinic costs more than the daily limit


@pytest.mark.parametrize(
    "rules, code",
    [
        ([BUY | {"price": 10**9}], "INVALID_PRICE"),
        ([BUY | {"high": 100 * LOT}], "INVALID_UNIT"),
        ([BUY | {"cap": 0}], "INVALID_UNIT"),
        ([BUY | {"res": "water"}], "RULE_FORBIDDEN"),
        ([BUY | {"kind": "tax"}], "RULE_FORBIDDEN"),
        ([BUY, BUY], "CONFLICT"),
        ([BUY, SELL | {"low": 150 * LOT}], "CONFLICT"),
    ],
)
def test_bad_rules_are_refused(rules, code):
    w = world(1)
    with pytest.raises(RuleError, match=code):
        switch(w, rules)
    assert w.countries["c0"].autopilot == {}


def test_the_suggestion_is_valid_and_survives_a_restart():
    w = world(3)
    for n, cid in enumerate(w.countries):
        w.countries[cid].stage = 2
        switch(w, autopilot.suggest(w, w.countries[cid]), pause=True, key=f"s{n}", cid=cid)
    w.run_until(20 * HOUR)
    other = type(w).loads(w.dumps(), w.rules, w.catalog)
    for x in (w, other):
        x.run_until(3 * DAY)
        x.check()
    assert w.state_hash == other.state_hash
    assert all(c.debt == 0 and c.tax_next == -1 and not w.contracts for c in w.countries.values())


def test_renewed_orders_are_no_news():
    w = world(2)
    switch(w, [SELL])
    w.run_until(2 * DAY)
    assert w.trade_count == 0 and len(w.orders) == 1
    assert [e["kind"] for e in w.countries["c0"].events] == ["auto_sell"]
