import json
from math import hypot

import pytest
from app.content import load_catalog
from app.domain import layout, towns
from app.domain.errors import RuleError
from app.domain.geography import SCALE, generate_map
from app.domain.rules import HOUR, LOT, C
from app.domain.world import World
from helpers import give, world
from test_commands import call, code, hours, land, ok, snapshot

__all__ = ["land"]
HOME = [5000, 5000]


def found(w, key, x, y):
    return w.submit(key, "c0", "found_town", x=x, y=y, center=HOME)


def test_a_town_costs_money_materials_and_time_and_then_has_places():
    w = world()
    c = w.countries["c0"]
    before, stone = w.ledger[c.acct("gov")], w.goods.have(c.acct("firm"), "stone")
    project = found(w, "a", 6000, 5000)
    assert before - w.ledger[c.acct("gov")] == 5_000_000 * C
    assert stone - w.goods.have(c.acct("firm"), "stone") == 200 * LOT
    with pytest.raises(RuleError, match="plot"):  # not before it stands
        w.submit("b", "c0", "build", type="farm", plot=1000)
    w.run_until(12 * HOUR)
    assert c.towns == [{"id": 1, "name": c.towns[0]["name"], "x": 6000, "y": 5000, "project": 0}]
    assert not c.projects and project and c.completed == 0  # a town is not a building
    w.submit("c", "c0", "build", type="farm", plot=1000)
    with pytest.raises(RuleError):
        w.submit("d", "c0", "build", type="farm", plot=1000 + layout.TOWN_PLOTS)
    assert c.plots["1000"][0] == "farm"
    w.check()
    again = World.from_state(json.loads(json.dumps(w.to_state())), w.rules, load_catalog())
    assert again.countries["c0"].towns == c.towns
    again.check()


def test_each_town_costs_more_and_a_cancelled_one_is_paid_back():
    w = world()
    c = w.countries["c0"]
    before = w.ledger[c.acct("gov")]
    first = found(w, "a", 6000, 5000)
    assert towns.quote(w, c)["cost"] == 7_500_000 * C
    w.submit("b", "c0", "cancel_project", project=first)
    assert c.towns == [] and w.ledger[c.acct("gov")] == before
    w.check()


@pytest.mark.parametrize("x,y", [(5600, 5000), (5000, 5300)])
def test_a_town_needs_distance(x, y):
    w = world()
    with pytest.raises(RuleError, match="capital"):
        found(w, "a", x, y)
    give(w, "c0", "stone", 1000)
    found(w, "b", 6000, 5000)
    with pytest.raises(RuleError, match="another town"):
        found(w, "c", 6500, 5000)


@pytest.mark.parametrize("seed", range(3))
def test_every_country_has_room_for_towns_also_by_the_sea(seed):
    for s in generate_map(seed, 48, ["forest", "fuel", "iron", "stone"], 3).sites:
        ring = tuple((x * SCALE, y * SCALE) for x, y in s.border)
        signs = tuple((x * SCALE, y * SCALE) for x, y in s.deposit_places.values())
        home = [v * SCALE for v in s.center]
        good = 0
        for x in range(min(p[0] for p in ring), max(p[0] for p in ring), 160):
            for y in range(min(p[1] for p in ring), max(p[1] for p in ring), 160):
                if hypot(x - home[0], (y - home[1]) / layout.FLATTEN) < layout.TOWN_FROM_CAPITAL:
                    continue
                try:
                    layout.check_ground(ring, (x, y), signs)
                    good += 1
                except RuleError:
                    pass
        assert good >= 6, (s.slot, good)


def spot(api, path, who):
    """Land for a town, found as a player would: by trying."""
    row = api.sql(
        "SELECT ST_XMin(border) x0, ST_XMax(border) x1, ST_YMin(border) y0, ST_YMax(border) y1 "
        f"FROM charters WHERE id = '{path.split('/')[1]}'"
    )[0]
    for x in range(int(row["x0"]) * SCALE, int(row["x1"]) * SCALE, 200):
        for y in range(int(row["y0"]) * SCALE, int(row["y1"]) * SCALE, 200):
            p = ok(call(api, "POST", f"{path}/towns/preview", who, {"x": x, "y": y}))
            if p["problem"] is None:
                return x, y, p
    raise AssertionError("no land")


def test_a_president_founds_a_town_and_builds_there(api, land):
    path, ann = land[0]
    x, y, preview = spot(api, path, ann)
    assert preview["price_minor"] == 5_000_000 * C and preview["payer"] == "treasury"
    body = {"x": x, "y": y, "max_price_minor": preview["price_minor"]}
    assert code(call(api, "POST", f"{path}/towns", ann, body | {"max_price_minor": 1})) == (
        409,
        "STALE_PREVIEW",
    )
    first = ok(call(api, "POST", f"{path}/towns", ann, body, "town-0001"))
    again = ok(call(api, "POST", f"{path}/towns", ann, body, "town-0001"))
    assert first["result"] == again["result"] and len(again["management"]["towns"]) == 1
    town = again["management"]["towns"][0]
    assert town["project"] == first["result"] and len(town["places"]) >= layout.TOWN_ROOM
    assert again["management"]["projects"][0]["type"] == "town"
    hours(api, 12)
    state = ok(api.get(f"{path}/management", headers=ann))
    assert state["towns"][0]["project"] is None
    assert any(town["name"] in m["text"] for m in state["messages"])
    farm = {"type": "farm", "plot": 1003, "max_price_minor": 10**12}
    built = ok(call(api, "POST", f"{path}/projects", ann, farm, "farm-0001"))["management"]
    assert {"plot": 1003, "type": "farm", "level": -1, "project": built["projects"][0]["id"]} in built[
        "on_plots"
    ]


def test_a_town_cannot_stand_on_foreign_land(api, land):
    (path, ann), (other, bob) = land
    x, y, _ = spot(api, other, bob)
    before = snapshot(api)
    body = {"x": x, "y": y, "max_price_minor": 10**12}
    assert "not yours" in call(api, "POST", f"{path}/towns", ann, body).json()["error"]["message"]
    assert code(call(api, "POST", f"{other}/towns", ann, body))[1] == "FORBIDDEN"
    assert snapshot(api) == before
