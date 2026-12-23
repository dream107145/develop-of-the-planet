"""The Stage 4 exit gate, as far as a computer can check it. Whether new people understand the
game needs people.

The tutorial itself is played in test_practice.py, and through the real window in test_client.py.
"""

import json
import time
from statistics import mean

import pytest
from app.domain import season
from app.domain.agents import STRATEGIES
from app.domain.errors import RuleError
from app.domain.rules import LOT, PPM, C
from test_claims import claim, sound
from test_commands import call, hours, ok
from test_computers import _free, fill

from simulation_lab.planet import Planet

NAMES = list(STRATEGIES)
POINT = PPM // 100


def attempt(w, cid, command, **args):
    try:
        return w.submit(f"extra-{w.last_id}-{len(w.done)}", cid, command, **args)
    except RuleError:
        return None


def deal(w, seller, buyer, lots, price):
    order = {"actor": "firm", "res": "food", "price": price, "qty": lots * LOT, "hours": 1}
    attempt(w, seller, "order", side="sell", **order)
    attempt(w, buyer, "order", side="buy", max_total=2 * 10**9, **order)


def one_ordinary_lot(w):
    """What anyone can do: buy one lot a day from somebody else."""
    deal(w, "n02", "n00", 1, 1_700 * C)
    deal(w, "n03", "n01", 1, 1_700 * C)


def circle(w):
    deal(w, "n00", "n01", 60, 1_700 * C)
    deal(w, "n01", "n00", 60, 1_700 * C)


def gifts(w):
    deal(w, "n01", "n00", 300, 850 * C)


def tiny_contracts(w):
    for a, b in (("n00", "n01"), ("n01", "n00")):
        terms = {"side": "sell", "res": "food", "qty": LOT, "price": 1_700 * C, "days": 2}
        if made := attempt(w, a, "contract_offer", partner=b, **terms):
            attempt(w, b, "contract_accept", contract=made, actor="firm")


def play(seed, extra, days=16):
    """Eight scripted countries. The first two are friends who do something extra every day."""
    p = Planet(seed, [(NAMES[n % 5], "plains", 1.0) for n in range(8)])
    for _ in range(days):
        extra(p.w)
        p.run(1)
    scores = {r["id"]: r["values"]["overall"] for r in season.table(p.w)}
    return p.w, scores


@pytest.mark.parametrize("seed", (1, 2))
def test_cheating_friends_gain_nothing_over_one_ordinary_trade_a_day(seed):
    _, fair = play(seed, one_ordinary_lot)
    for trick, found in ((circle, "circle"), (gifts, "gift"), (tiny_contracts, None)):
        w, scores = play(seed, trick)
        for cid in ("n00", "n01"):
            assert scores[cid] - fair[cid] < POINT, (trick.__name__, cid, scores[cid], fair[cid])
        assert [x.kind for x in w.reviews] == ([found] if found else [])
        if found:  # while it is being checked, the volume earns no place either
            rows = {r["id"]: r for r in season.table(w)}
            assert "trade" not in rows["n00"]["places"] and "overall" in rows["n00"]["places"]


def test_late_joiners_are_ranked_apart_and_do_no_worse_at_the_same_age():
    """They even do better, because an older planet already sells cement and steel."""
    p = Planet(3, [(NAMES[n % 5], "plains", 1.0) for n in range(10)], slots=15)
    p.run(13)
    first = [r["values"]["overall"] for r in season.table(p.w)]
    p.run(27)
    late = [p.join(s, "plains") for s in NAMES]
    p.run(13)
    rows = {r["id"]: r for r in season.table(p.w)}
    assert {rows[x]["division"] for x in late} == {0} and rows["n00"]["division"] == 1
    assert sorted(rows[x]["places"]["overall"] for x in late) == [1, 2, 3, 4, 5]
    assert mean(rows[x]["values"]["overall"] for x in late) > mean(first) - 3 * POINT


def test_scores_after_an_outage_equal_those_without_one(api, make_planet, make_players):
    """Two equal planets: one is updated every hour, the other stands still for five days and catches up."""
    answers = []
    for steps in ([1] * 24 + [24] * 8, [24, 5 * 24, 3 * 24]):
        api.planet = planet = make_planet(12)
        fill(api, planet)
        players = make_players(2)
        free = _free(api, planet)
        for n, player in enumerate(players):
            r = claim(api, planet, free[n], player, country_name=f"Land {n}")
            path = f"countries/{r.json()['country']['id']}"
            body = ok(api.get(f"{path}/autopilot", headers=player))["suggestion"]
            ok(call(api, "PUT", f"{path}/autopilot", player, body, "autopilot-1"))
        for n in steps:
            hours(api, n)
        r = ok(api.get(f"planets/{planet}/rankings"))
        for d in r["divisions"]:
            for c in d["countries"]:
                c.pop("player")  # each player has another name
        answers.append(json.dumps(r, sort_keys=True))
        sound(api)
    assert answers[0] == answers[1]


def test_the_rankings_of_a_large_planet_are_quick():
    p = Planet(1, [(NAMES[n % 5], "plains", 1.0) for n in range(48)])
    p.run(8)
    start = time.perf_counter()
    rows = season.table(p.w)
    assert len(rows) == 48 and time.perf_counter() - start < 0.5
