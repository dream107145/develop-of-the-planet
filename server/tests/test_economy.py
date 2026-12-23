import pytest
from app.domain import economy, layout
from app.domain.errors import RuleError
from app.domain.rules import PPM, C
from helpers import DAY, LOT, give, world


def test_doc15_worked_day_is_exact():
    w = world(journal=True)
    w.run_until(DAY)
    w.check()
    start = w.rules.endowment
    change = {a: w.ledger[f"c0:{a}"] - start[a] for a in start}
    assert change == {"home": 4512 * C, "firm": -5400 * C, "gov": 888 * C}
    assert w.ledger["c0:payroll"] == 0
    taxes = sum(p["c0:gov"] for memo, p in w.ledger.journal if memo == "income tax")
    assert taxes == 432_888 * C


def test_doc15_worked_day_physical_flows():
    w = world()
    w.run_until(DAY)
    made, used = w.goods.sources["food"], w.goods.sinks["food"]
    assert made["produced"] == 1000 * LOT and used["consumed"] == 1000 * LOT
    assert used["spoiled"] == 15 * LOT  # 0.5% of 3,000
    assert w.goods.sinks["medicine"]["used"] == 2 * LOT
    day = w.countries["c0"].history[0]
    assert all(day[k] == PPM for k in ("food", "water", "power", "shelter"))
    assert day["health"] == day["education"] == 200_000
    assert day["gdp"] == w.baseline_gdp


def test_money_is_conserved_for_90_days():
    w = world(2)
    for d in range(1, 91):
        w.run_until(d * DAY)
        w.check()


def scenario(w):
    """Shortages, empty and full storage, poverty, trade and construction, all in one run."""
    a, b = w.countries["c0"], w.countries["c1"]
    a.bld.update(steel_mill=[2, 0, 0], iron_mine=[1, 0, 0], consumer_workshop=[1, 0, 0])
    b.bld.update(medicine_lab=[1, 0, 0], cement_mill=[1, 1, 0], quarry=[2, 0, 0])
    layout.fill(w, a)
    layout.fill(w, b)
    b.quality.update(farm=870, renewable_power=930)
    a.deposits["iron"] = 130 * LOT
    w.goods.remove("c1:firm", "food", 2990 * LOT, "test")
    w.ledger.move("test", "c1:home", "reserve", w.ledger["c1:home"] - 900_000 * C)
    w.ledger.move("test", "c0:home", "reserve", w.ledger["c0:home"] - 60_000 * C)  # broke mid-hour
    give(w, "c0", "timber", 9700)
    w.submit("b1", "c0", "build", type="farm")
    w.submit("s", "c0", "order", actor="firm", res="food", side="sell", price=170_000, qty=300 * LOT)
    w.submit(
        "o",
        "c1",
        "order",
        actor="firm",
        res="food",
        side="buy",
        price=180_000,
        qty=200 * LOT,
        max_total=40_000_000,
    )
    w.run_until(3 * DAY)
    w.check()
    return w


def test_batching_equals_minute_by_minute(monkeypatch):
    fast = scenario(world(2))
    real = economy.run_span
    monkeypatch.setattr(economy, "run_span", lambda w, c, k: k == 1 and real(w, c, 1))
    slow = scenario(world(2))
    assert fast.countries["c1"].history[-1]["food"] < PPM  # the scenario really has a shortage
    assert fast.countries["c0"].history[0]["power"] < PPM  # and a household that runs out of cash
    assert fast.state_hash == slow.state_hash


def test_unfunded_shifts_are_not_worked():
    w = world()
    w.ledger.move("test", "c0:firm", "reserve", w.ledger["c0:firm"])
    w.ledger.move("test", "c0:gov", "reserve", w.ledger["c0:gov"])
    w.run_until(DAY)
    w.check()
    day = w.countries["c0"].history[0]
    assert day["employment"] < 352_000 and day["food"] == PPM  # stock covers the first day


def test_lower_staffing_saves_wages():
    w = world()
    w.submit("t", "c0", "staffing", type="water_plant", target=800_000)
    w.run_until(DAY)
    day = w.countries["c0"].history[0]
    assert day["water"] == PPM and day["profit"] == (-5400 + 4000 * 20) * C


def test_unpaid_upkeep_lowers_condition():
    w = world()
    w.countries["c0"].day["upkeep_due:firm"] = 10 * w.countries["c0"].population
    w.run_until(DAY)
    assert w.countries["c0"].condition["farm"] < PPM
    assert w.countries["c0"].condition["clinic"] == PPM


def test_tax_is_bounded():
    w = world()
    with pytest.raises(RuleError, match="OVER_CAP"):
        w.submit("x", "c0", "income_tax", rate=250_001)


def test_a_new_tax_rate_starts_the_next_day():
    w, same = world(), world()
    c = w.countries["c0"]
    w.submit("a", "c0", "income_tax", rate=0)
    w.submit("b", "c0", "income_tax", rate=250_000)  # changing your mind replaces the first choice
    w.run_until(DAY)
    same.run_until(DAY)
    assert c.history[0]["receipts"] == same.countries["c0"].history[0]["receipts"]
    assert (c.income_tax, c.tax_next) == (250_000, -1)
    w.run_until(2 * DAY)
    assert c.history[1]["receipts"] > c.history[0]["receipts"] * 2 * 9 // 10
    w.submit("c", "c0", "income_tax", rate=100_000)
    w.submit("d", "c0", "income_tax", rate=250_000)  # back to today's rate: nothing is pending
    assert c.tax_next == -1


def test_shortage_lowers_productivity_after_a_day_of_grace():
    w = world()
    c = w.countries["c0"]
    w.goods.remove("c0:firm", "food", 3000 * LOT, "test")
    c.bld["farm"] = [5, 0, 0]
    w.run_until(DAY)
    assert c.productivity == PPM and c.short_days == 1
    w.run_until(2 * DAY)
    assert PPM * 85 // 100 < c.productivity < PPM * 95 // 100  # food is one of four needs, about half met


def test_extra_demand_grows_with_stage():
    w = world()
    c = w.countries["c0"]
    seen = []
    for c.stage in range(1, 7):
        seen.append(economy._discretionary(w, c) // (100 * LOT))
    assert seen == [1, 3, 6, 8, 10, 10]
