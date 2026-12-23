"""The National Development Index against examples worked out by hand (doc 16 section 3; decisions U2, U3)."""

import pytest
from app.content import load_catalog
from app.domain import score
from app.domain.rules import DAY, HOUR, LOT, PPM, C, Rules
from app.domain.world import World

DAY_1 = {
    "gdp": 4_000_000 * C,  # 4 C a person of the 5 C wanted: 80%
    "employment": 350_000,  # 35% of the 70% wanted: 50%
    "welfare": 800_000,
    "tech": 2,  # of 5
    "shelter": PPM,
    "water": 900_000,
    "power": 700_000,
    "handled": 1,
    "gov": 100 * C,
    "gov_cost": 70 * C,
    "receipts": 50 * C,  # the treasury loses 20 C a day, so its money lasts 5 of the 10 days wanted
    "debt_service": 5 * C,  # 10% of receipts
    "contracts": 333_333,
    "partners": 2,  # of 5
    "environment": 950_000,
}
EXPECTED = {
    "economy": 710_000,  # 70% of 80% + 30% of 50%
    "welfare": 800_000,
    "technology": 400_000,
    "infrastructure": 950_000,  # 50% + 25% of 80% + 25%
    "finance": 660_000,  # 60% of 50% + 40% of 90%
    "diplomacy": 353_333,  # 70% of a third + 30% of 40%
    "environment": 950_000,
}


def test_the_worked_example():
    assert score.parts(Rules(), 1_000_000, DAY_1) == EXPECTED
    assert sum(score.WEIGHTS.values()) == 100
    # 17.75 + 16 + 6 + 14.25 + 6.6 + 3.53333 + 4.75 points
    assert sum(v * score.WEIGHTS[k] for k, v in EXPECTED.items()) // 100 == 688_833


@pytest.mark.parametrize(
    "change, part, expected",
    [
        ({"gdp": 9_000_000 * C}, "economy", 850_000),  # more than wanted counts as 100%
        ({"gdp": -5}, "economy", 150_000),
        ({"tech": 17}, "technology", PPM),
        ({"handled": 0}, "infrastructure", 700_000),  # no goods moved: no points for logistics
        ({"receipts": 80 * C, "debt_service": 0}, "finance", PPM),  # no loss: the money lasts
        ({"receipts": 0, "debt_service": 1}, "finance", 85_714),  # debts without income: 1/7 of 60%
        ({"gov": 0}, "finance", 360_000),
        ({"contracts": 0, "partners": 9}, "diplomacy", 300_000),
    ],
)
def test_edges(change, part, expected):
    assert score.parts(Rules(), 1_000_000, DAY_1 | change)[part] == expected


def world(n=4):
    w = World(Rules(), load_catalog(), n, 1)
    for i in range(n):
        w.activate(i, f"c{i}", position=i)
        w.countries[f"c{i}"].stage = 2
    return w


def agree(w, a, b, lots, days=2):
    n = w.last_id
    k = w.submit(
        f"o{n}", a, "contract_offer", partner=b, side="sell", res="food", qty=lots, price=1_700 * C, days=days
    )
    w.submit(f"a{n}", b, "contract_accept", contract=k)


def part(w, cid):
    return score.contract_part(w, w.countries[cid])


def test_tiny_contracts_between_friends_earn_nothing():
    w = world()
    for _ in range(10):
        agree(w, "c0", "c1", LOT)  # two lots in all, worth 3,400 C
    w.run_until(3 * DAY)
    assert not w.contracts and w.countries["c0"].contracts_met == 20
    assert part(w, "c0") == part(w, "c1") == 0


def test_real_contracts_need_three_different_partners():
    w = world()
    for _ in range(3):
        agree(w, "c0", "c1", 30 * LOT)  # 102,000 C each, always with the same friend
    w.run_until(3 * DAY)
    assert part(w, "c0") == part(w, "c1") == PPM // 3
    agree(w, "c0", "c2", 30 * LOT)
    agree(w, "c0", "c3", 30 * LOT)
    w.run_until(6 * DAY)
    assert part(w, "c0") == PPM and part(w, "c2") == PPM // 3


def test_a_missed_delivery_lowers_the_part():
    w = world()
    for other in ("c1", "c2", "c3"):
        agree(w, "c0", other, 60 * LOT)
    agree(w, "c0", "c1", 1_000 * LOT, days=3)
    c = w.countries["c0"]
    w.goods.remove(c.acct("firm"), "food", w.goods.have(c.acct("firm"), "food") - 1_200 * LOT, "test")
    c.target["farm"] = 0
    w.run_until(5 * DAY)
    assert 0 < c.contracts_met < c.contracts_due and len(c.pacts) == 3
    assert part(w, "c0") == c.contracts_met * PPM // c.contracts_due


def test_only_whole_days_are_scored_and_the_week_is_averaged():
    w = World(Rules(), load_catalog(), 2, 1)
    w.activate(0, "early")
    w.run_until(5 * HOUR)
    w.activate(1, "late")
    w.run_until(9 * DAY)
    early, late = (w.countries[k] for k in ("early", "late"))
    assert late.history[0]["score"] is None and early.history[0]["score"] is not None
    assert all(0 < d["score"] <= PPM for d in late.history[1:])
    last = [d["score"] for d in early.history[-7:]]
    assert score.average(w.rules, early.history) == sum(last) // 7
    assert score.average(w.rules, late.history[:1]) is None


def test_the_reserve_is_no_trading_partner():
    w = world(1)
    w.submit("k", "c0", "purchase", res="stone", qty=LOT, actor="firm")
    w.run_until(DAY)
    assert w.countries["c0"].trades == 1 and w.countries["c0"].history[0]["partners"] == 0


def test_upgrading_the_same_kind_again_does_not_count():
    c = world(1).countries["c0"]
    c.bld["farm"] = [2, 6, 2]
    assert score.upgraded_kinds(c) == 1
    c.bld["water_plant"] = [9, 1, 0]
    assert score.upgraded_kinds(c) == 2
