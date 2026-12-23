"""The suggested next steps: they fit the situation and the focus, and they can be followed."""

from app.content import load_catalog
from app.domain.rules import DAY, LOT, C, Rules
from app.domain.world import World
from app.services.goals import next_steps
from app.services.management import describe
from test_commands import ok


def country(stage=1, days=2):
    w = World(Rules(), load_catalog(), 3, 1)
    c = w.activate(0, "a", deposits=("forest", "iron", "stone", "fuel"))
    c.stage = stage
    w.run_until(days * DAY)
    return w, c


def steps(w, c, focus="food"):
    return next_steps(w, c, focus, describe(w, c)["warnings"])


def test_a_new_country_first_builds_what_suits_its_focus_and_trades():
    w, c = country()
    for focus, bid in (("food", "farm"), ("industry", "warehouse"), ("trade", "transport_terminal")):
        first, second = steps(w, c, focus)[:2]
        assert (first["screen"], first["type"]) == ("build", bid) and second["screen"] == "market"
    w.submit("k", c.id, "build", type="farm")
    assert steps(w, c)[0]["screen"] == "market"


def test_urgent_problems_come_first():
    w, c = country()
    w.ledger.move("test", c.acct("gov"), "reserve", w.ledger[c.acct("gov")])
    assert steps(w, c)[0]["screen"] == "recovery"


def test_the_second_stage_asks_for_industry_and_never_twice_for_the_same():
    w, c = country(stage=2)
    for focus, bid in (("food", "medicine_lab"), ("industry", "cement_mill"), ("trade", "consumer_workshop")):
        assert steps(w, c, focus)[0]["type"] == bid
    c.bld["cement_mill"] = [1, 0, 0]
    assert "running" in steps(w, c, "industry")[0]["text"]


def test_every_suggested_building_can_be_built_or_upgraded():
    for stage in (1, 2, 3):
        w, c = country(stage)
        w.ledger.move("test", "reserve", c.acct("firm"), 10**8 * C // 100)
        for res in ("timber", "stone", "cement", "steel", "machinery"):
            w.goods.add(c.acct("firm"), res, 900 * LOT, "test")
        for focus in ("food", "industry", "trade"):
            for s in steps(w, c, focus):
                if s["screen"] == "build":
                    offer = next(o for o in describe(w, c)["catalog"] if o["type"] == s["type"])
                    assert offer["locked"] is None, s
                elif s["screen"] == "building":
                    assert c.count(s["type"]), s


def test_the_answer_holds_at_most_three(api, make_planet, make_players):
    from test_claims import claim

    [ann] = make_players(1)
    r = claim(api, make_planet(3), 0, ann)
    state = ok(api.get(f"countries/{r.json()['country']['id']}/management", headers=ann))
    assert 1 <= len(state["next_steps"]) <= 3
    assert all(set(s) == {"text", "why", "screen", "type"} for s in state["next_steps"])
