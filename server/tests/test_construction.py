import pytest
from app.domain.errors import RuleError
from app.domain.rules import HOUR, PPM, C, Rules
from helpers import DAY, LOT, give, world


def test_building_is_charged_once_and_completes():
    w = world(journal=True)
    w.submit("k", "c0", "build", type="farm")
    assert w.ledger["c0:projects"] == 1_200_000 * C
    w.run_until(4 * HOUR)
    w.check()
    c = w.countries["c0"]
    assert c.bld["farm"] == [11, 0, 0] and not c.projects and w.ledger["c0:projects"] == 0
    paid = -sum(p["c0:projects"] for _, p in w.ledger.journal if p.get("c0:projects", 0) < 0)
    assert paid == 1_200_000 * C
    assert w.goods.sinks["timber"]["built"] == 40 * LOT
    assert w.goods.sinks["machinery"]["built"] == 4 * LOT


def test_public_project_is_paid_by_treasury():
    w = world()
    before = w.ledger["c0:gov"]
    w.submit("k", "c0", "build", type="clinic")
    assert before - w.ledger["c0:gov"] == 1_400_000 * C


def test_cancel_returns_only_what_is_left():
    w = world()
    pid = w.submit("k", "c0", "build", type="farm")
    w.run_until(HOUR)
    p = w.countries["c0"].projects[0]
    unspent = p.cost - p.paid_home - p.paid_firm
    before = w.ledger["c0:firm"]
    w.submit("x", "c0", "cancel_project", project=pid)
    w.check()
    assert w.ledger["c0:firm"] - before == unspent < p.cost
    assert w.goods.have("c0:firm", "timber") == 490 * LOT
    with pytest.raises(RuleError, match="CONFLICT"):
        w.submit("y", "c0", "cancel_project", project=pid)


def test_upgrade_follows_doc18_table():
    w = world()
    c = w.countries["c0"]
    with pytest.raises(RuleError, match="RULE_FORBIDDEN"):
        w.submit("u", "c0", "upgrade", type="farm", level=0)
    c.stage = 3
    w.submit("u", "c0", "upgrade", type="farm", level=0)
    p = c.projects[0]
    assert p.cost == 420_000 * C and p.minutes == HOUR and p.materials["machinery"] == 1400
    w.run_until(HOUR)
    assert c.bld["farm"] == [9, 1, 0]
    made = w.goods.sources["food"]["produced"]
    w.run_until(HOUR + DAY)
    # Close to 9 + 1.2 farms: the day roll-over is not aligned, so only rounding differs.
    assert abs(w.goods.sources["food"]["produced"] - made - 1020 * LOT) <= 1


@pytest.mark.parametrize(
    "bid,code",
    [("iron_mine", "RULE_FORBIDDEN"), ("coal_mine", "UNKNOWN_BUILDING"), ("farm", "INSUFFICIENT_STOCK")],
)
def test_rejections_change_nothing(bid, code):
    w = world()
    if bid == "farm":
        w.goods.remove("c0:firm", "machinery", 37 * LOT, "test")
    before = w.state_hash
    with pytest.raises(RuleError, match=code):
        w.submit("k", "c0", "build", type=bid)
    assert w.state_hash == before


def test_plot_limit_and_crowding():
    from app.domain.construction import quote

    w = world(rules=Rules(plots=57))
    with pytest.raises(RuleError, match="OVER_CAP"):
        w.submit("k", "c0", "build", type="farm")
    c = w.countries["c0"]
    base = quote(w, c, "farm")["cost"]
    c.bld["farm"][0] += 12
    assert quote(w, c, "farm")["cost"] == base * 106 // 100
    c.bld["farm"][0] += 80
    assert quote(w, c, "farm")["cost"] == base * 140 // 100


def test_contractor_share_setting_conserves_money():
    w = world(rules=Rules(contractor_share=PPM // 3))
    w.submit("k", "c0", "build", type="housing_district")
    w.run_until(DAY)
    w.check()
    assert w.ledger["c0:projects"] == 0


def test_the_queue_holds_at_most_48_hours_of_work():
    w = world()
    give(w, "c0", "stone", 5000)
    give(w, "c0", "cement", 3000)
    give(w, "c0", "steel", 1000)
    for n in range(8):  # eight clinics of six hours
        w.submit(f"k{n}", "c0", "build", type="clinic")
    with pytest.raises(RuleError, match="48 hours"):
        w.submit("more", "c0", "build", type="clinic")
    w.run_until(HOUR)
    w.run_until(6 * HOUR)
    w.submit("later", "c0", "build", type="clinic")
    w.check()


def test_extractor_needs_its_deposit():
    from app.content import load_catalog
    from app.domain.world import World

    w = World(Rules(), load_catalog(), 1)
    c = w.activate(0, "c0", deposits=("forest",))
    c.stage = 2
    with pytest.raises(RuleError, match="RULE_FORBIDDEN"):
        w.submit("a", "c0", "build", type="iron_mine")
    w.submit("b", "c0", "build", type="timber_mill")
    w.run_until(2 * DAY)
    w.check()
    assert set(c.deposits) == {"forest"}
