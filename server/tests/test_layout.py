import random
from math import dist

import pytest
from app.domain import layout
from app.domain.errors import RuleError
from app.domain.geography import SCALE, generate_map
from app.domain.rules import HOUR
from app.domain.world import World
from helpers import give, world


@pytest.mark.parametrize("seed", range(6))
def test_every_country_has_room_for_650_separate_plots(seed):
    for s in generate_map(seed, 48, ["forest", "fuel", "iron", "stone"], 3).sites:
        ring = tuple((x * SCALE, y * SCALE) for x, y in s.border)
        signs = tuple((x * SCALE, y * SCALE) for x, y in s.deposit_places.values())
        spots = layout.places(ring, (s.center[0] * SCALE, s.center[1] * SCALE), signs, 650)
        assert len(set(spots)) == 650
        for x, y in spots:
            crossings = sum(
                (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]
                for a, b in zip(ring, ring[1:], strict=False)
            )
            assert crossings % 2 == 1
        nearest = min(dist(a, b) for n, a in enumerate(spots) for b in spots[:n])
        assert nearest >= 31, nearest  # half a plot across and half a plot down


def test_the_town_is_built_in_blocks_around_a_square():
    ring = ((0, 0), (4000, 0), (4000, 4000), (0, 4000), (0, 0))
    spots = layout.places(ring, (2000, 2000), (), 40)
    along = [
        ((x - 2000) + (y - 2000) / layout.FLATTEN, (y - 2000) / layout.FLATTEN - (x - 2000)) for x, y in spots
    ]
    blocks = [(round(u / layout.BLOCK), round(v / layout.BLOCK)) for u, v in along]
    assert (0, 0) not in blocks
    for n in range(0, 40, 4):  # one block is filled before the next begins
        assert len(set(blocks[n : n + 4])) == 1
    assert len(set(blocks)) == 10


def test_starting_country_stands_on_57_plots():
    c = world().countries["c0"]
    assert set(c.plots) == {str(n) for n in range(57)}
    assert c.plots["0"] == ["housing_district", 0, 0] and c.plots["56"] == ["farm", 0, 0]


def test_a_plot_follows_its_building_from_start_to_upgrade():
    w = world()
    c = w.countries["c0"]
    first = w.submit("a", "c0", "build", type="farm", plot=70)
    assert c.plots["70"] == ["farm", -1, first]
    second = w.submit("b", "c0", "build", type="farm", plot=71)
    w.submit("c", "c0", "cancel_project", project=second)
    assert "71" not in c.plots
    w.run_until(4 * HOUR)
    assert c.plots["70"] == ["farm", 0, 0]
    c.stage = 3
    up = w.submit("d", "c0", "upgrade", type="farm", level=0, plot=70)
    assert c.plots["70"] == ["farm", 0, up]
    with pytest.raises(RuleError, match="free to upgrade"):
        w.submit("e", "c0", "upgrade", type="farm", level=0, plot=70)
    w.run_until(5 * HOUR)
    assert c.plots["70"] == ["farm", 1, 0] and c.bld["farm"] == [10, 1, 0]
    w.check()


@pytest.mark.parametrize("plot", [0, 56, 500, -1])
def test_plots_that_cannot_be_built_on(plot):
    w = world()
    before = w.state_hash
    with pytest.raises(RuleError):
        w.submit("a", "c0", "build", type="farm", plot=plot)
    assert w.state_hash == before


@pytest.mark.parametrize("seed", range(8))
def test_plots_always_match_the_economy(seed):
    """Random building, upgrading and cancelling; `check` compares plots with building counts every time."""
    rng, w = random.Random(seed), world()
    c = w.countries["c0"]
    c.stage = 3
    for res in ("stone", "timber", "cement", "steel", "machinery"):
        give(w, "c0", res, 1500)
    for n in range(220):
        bid = rng.choice(["farm", "clinic", "steel_mill", "warehouse", "quarry"])
        plot = rng.choice([None, rng.randrange(-2, 105)])
        action = rng.random()
        try:
            if action < 0.5:
                w.submit(f"{n}", "c0", "build", type=bid, plot=plot)
            elif action < 0.9:
                w.submit(f"{n}", "c0", "upgrade", type=bid, level=rng.randrange(2), plot=plot)
            elif c.projects:
                w.submit(f"{n}", "c0", "cancel_project", project=rng.choice(c.projects).id)
        except RuleError:
            pass
        w.check()
        if rng.random() < 0.6:
            w.run_until(w.minute + HOUR)
            w.check()
    assert c.completed > 3 and c.upgrades > 1
    copy = World.loads(w.dumps(), w.rules, w.catalog)
    copy.check()
    copy.run_until(w.minute + 5 * HOUR)
    w.run_until(w.minute + 5 * HOUR)
    assert copy.state_hash == w.state_hash
