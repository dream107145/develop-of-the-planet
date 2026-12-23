import pytest
from app.domain import diagnosis
from app.domain.rules import DAY, HOUR, LOT, PPM
from helpers import give, world


def add(w, bid, n=1):
    w.countries["c0"].bld[bid] = [n, 0, 0]


def limits(w, bid):
    return [(x["why"], x.get("resource")) for x in diagnosis.buildings(w, w.countries["c0"])[bid]["limits"]]


def test_a_healthy_start_has_no_complaints_and_looking_changes_nothing():
    w = world()
    before = w.state_hash
    state = diagnosis.buildings(w, w.countries["c0"])
    diagnosis.daily_flows(w, w.countries["c0"])
    assert w.state_hash == before
    assert all(s == {"run": PPM, "limits": []} for s in state.values())


def test_a_mill_without_ore_says_so_and_really_stands_still():
    w = world()
    add(w, "steel_mill")
    w.goods.remove("c0:firm", "iron_ore", 100 * LOT, "test")
    assert limits(w, "steel_mill") == [("input", "iron_ore")]
    assert diagnosis.buildings(w, w.countries["c0"])["steel_mill"]["run"] == 0
    steel = w.goods.have("c0:firm", "steel")
    w.run_until(HOUR)
    assert w.goods.have("c0:firm", "steel") == steel
    give(w, "c0", "iron_ore", 50)
    assert limits(w, "steel_mill") == []


def test_other_causes_are_named():
    w = world()
    c = w.countries["c0"]
    w.submit("s", "c0", "staffing", type="farm", target=500_000)
    c.condition["housing_district"] = 600_000
    assert limits(w, "farm") == [("staffing", None)]
    assert limits(w, "housing_district") == [("condition", None)]
    add(w, "iron_mine")
    c.deposits["iron"] = 0
    assert ("deposit", "iron") in limits(w, "iron_mine")
    c.bld["renewable_power"] = [7, 0, 0]
    assert ("input", "power") in limits(w, "farm")
    give(w, "c0", "timber", 9660)
    assert ("storage", None) in limits(w, "iron_mine")
    w.ledger.move("test", "c0:gov", "c0:home", w.ledger["c0:gov"])
    assert ("money", None) in limits(w, "clinic")


def test_a_local_supplier_is_enough():
    """Goods made in the same hour count, so a mill fed directly by a mine is not reported as starving."""
    w = world()
    add(w, "iron_mine")
    add(w, "steel_mill")
    w.goods.remove("c0:firm", "iron_ore", 100 * LOT, "test")
    assert limits(w, "steel_mill") == []


@pytest.mark.parametrize("bid, res", [("clinic", "medicine"), ("consumer_workshop", "timber")])
def test_days_left_match_what_happens(bid, res):
    w = world()
    c = w.countries["c0"]
    if not c.count(bid):
        add(w, bid)
    days = diagnosis.daily_flows(w, c)[res]["days_left"] / 100
    w.run_until(int(days - 1) * DAY)
    assert w.goods.have("c0:firm", res) > 0
    w.run_until(int(days + 2) * DAY)
    assert w.goods.have("c0:firm", res) == 0
