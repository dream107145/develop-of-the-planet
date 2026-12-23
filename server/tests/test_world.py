import json
import random

import pytest
from app.content import load_catalog
from app.domain import layout
from app.domain.errors import RuleError
from app.domain.rules import DAY, HOUR, PPM, C, Rules
from app.domain.world import World
from helpers import LOT, world
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st


def test_activation_happens_once():
    w = world(1, slots=3)
    before = w.state_hash
    with pytest.raises(RuleError, match="CHARTER_UNAVAILABLE"):
        w.activate(0, "thief")
    with pytest.raises(RuleError, match="DUPLICATE_CHARTER"):
        w.activate(1, "c0")
    assert w.state_hash == before
    assert w.ledger.genesis_total == 3 * 242_000_000 * C
    assert w.ledger["charter:0"] == 0 and w.ledger["charter:1"] == 220_000_000 * C


def test_repeated_command_has_one_effect():
    w = world()
    first = w.submit("same", "c0", "build", type="farm")
    before = w.state_hash
    assert w.submit("same", "c0", "build", type="farm") == first
    assert w.state_hash == before


def test_market_pauses_when_far_behind():
    w = world(2)
    with pytest.raises(RuleError, match="MARKET_PAUSED"):
        w.submit("o", "c0", "order", now=6 * HOUR + 1, actor="firm", res="food", side="sell", price=1, qty=1)


ACTIONS = st.lists(
    st.tuples(
        st.sampled_from(["c0", "c1", "c2"]),
        st.sampled_from(["build", "buy", "sell", "staff", "tax", "credit", "cancel", "upgrade"]),
        st.integers(0, 16),
        st.integers(1, 400),
        st.integers(0, 9),
    ),
    min_size=1,
    max_size=30,
)


def act(w, n, step):
    cid, kind, pick, size, _ = step
    kinds = sorted(w.catalog.buildings)
    goods = ["food", "timber", "stone", "steel", "cement", "machinery", "fuel", "medicine"]
    bid, res = kinds[pick], goods[pick % len(goods)]
    ref = w.catalog.resources[res].price
    key = f"k{n}"
    trade = dict(actor="firm", res=res, qty=size * 777)
    try:
        match kind:
            case "build":
                w.submit(key, cid, "build", type=bid)
            case "upgrade":
                w.submit(key, cid, "upgrade", type=bid, level=size % 2)
            case "sell":
                w.submit(key, cid, "order", side="sell", price=ref * (90 + pick) // 100, **trade)
            case "buy":
                w.submit(
                    key, cid, "order", side="buy", price=ref * 11 // 10, max_total=size * ref * 2, **trade
                )
            case "credit":
                trade["actor"] = "gov"
                w.submit(
                    key,
                    cid,
                    "order",
                    side="buy",
                    price=ref * 2,
                    max_total=size * ref * 2,
                    credit=True,
                    **trade,
                )
            case "staff":
                w.submit(key, cid, "staffing", type=bid, target=size * 2500)
            case "tax":
                w.submit(key, cid, "income_tax", rate=size * 600)
            case "cancel":
                if w.countries[cid].projects:
                    w.submit(key, cid, "cancel_project", project=w.countries[cid].projects[0].id)
    except RuleError:
        pass


def play(steps, restart_at=None):
    w = world(3, seed=7)
    w.loss_ppm = PPM // 10
    for c in w.countries.values():
        c.stage = 3
        w.goods.add(f"{c.id}:firm", "machinery", 60 * LOT, "test")
    for n, step in enumerate(steps):
        if n == restart_at:
            w = World.loads(w.dumps(), w.rules, w.catalog)
        act(w, n, step)
        act(w, n, step)  # a client retry
        w.run_until(w.minute + step[4] * HOUR)
        w.check()
    w.run_until((w.minute // DAY + 1) * DAY)
    w.check()
    return w


@given(ACTIONS, st.integers(0, 29))
@settings(max_examples=40, deadline=None, suppress_health_check=list(HealthCheck))
def test_random_play_reconciles_and_survives_a_restart(steps, cut):
    assert play(steps).state_hash == play(steps, cut % len(steps)).state_hash


def test_stop_in_the_middle_of_an_hour_and_resume():
    def run(stops):
        w = world(2)
        w.submit("s", "c0", "order", actor="firm", res="food", side="sell", price=170_000, qty=9 * LOT)
        w.submit(
            "b",
            "c1",
            "order",
            actor="firm",
            res="food",
            side="buy",
            price=170_000,
            qty=9 * LOT,
            max_total=9_000_000,
        )
        for t in stops:
            w.run_until(t)
            w = World.loads(w.dumps(), w.rules, w.catalog)
        return w.state_hash

    assert run([2 * DAY]) == run([5, 20, 95, 1000, 1445, 2 * DAY])


def test_snapshot_refuses_other_rules():
    w = world()
    with pytest.raises(RuleError, match="CONFLICT"):
        World.loads(w.dumps(), Rules(freight=1), load_catalog())


def test_deposits_are_dealt_evenly_three_per_location():
    from collections import Counter

    w = World(Rules(), load_catalog(), 48, seed=5)
    hands = Counter(w.deal_deposits(s) for s in range(48))
    assert all(len(set(h)) == 3 for h in hands) and set(hands.values()) == {12}
    assert set(w.activate(0, "c0").deposits) == set(w.deal_deposits(0))


def test_the_engine_does_not_depend_on_the_order_of_stored_entries():
    """A database may return rows in any order. Lists carry meaning in their order; tables do not."""
    rng = random.Random(4)

    def shuffled(value):
        if isinstance(value, list):
            return [shuffled(v) for v in value]
        if not isinstance(value, dict):
            return value
        keys = list(value)
        rng.shuffle(keys)
        return {k: shuffled(value[k]) for k in keys}

    def run(mix):
        w = world(3, seed=7)
        for c in w.countries.values():
            c.stage = 3
            c.bld |= {"medicine_lab": [1, 0, 0], "consumer_workshop": [2, 0, 0], "cement_mill": [1, 0, 0]}
            layout.fill(w, c)
        for n in range(40):
            act(w, n, (f"c{n % 3}", ["buy", "sell", "build", "staff"][n % 4], n % 17, 50 + n, 0))
            w.run_until(w.minute + 5 * HOUR)
            if mix:
                w = World.from_state(shuffled(json.loads(w.dumps())), w.rules, w.catalog)
        w.check()
        return w.state_hash

    assert run(False) == run(True)
