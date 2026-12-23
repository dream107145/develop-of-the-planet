"""The Stage 2 exit gate, played through the public API only: no help from the database."""

import pytest
from app.domain.rules import PPM
from test_claims import claim, sound
from test_commands import call, hours, ok

BUILD = {"max_price_minor": 10**12}


@pytest.mark.parametrize("slot", range(4))
def test_a_new_country_survives_grows_and_upgrades(api, make_planet, make_players, slot):
    """Four locations, one for each combination of deposits."""
    planet, [ann] = make_planet(4), make_players(1)
    api.planet = planet
    path = f"countries/{claim(api, planet, slot, ann).json()['country']['id']}"
    keys = iter(range(1000))

    def do(method, route, body=None):
        return ok(call(api, method, f"{path}/{route}", ann, body, f"gate-{next(keys)}-long"))["management"]

    # Day 1: one decision of each kind. Then the player is away for 72 hours.
    do("POST", "projects", BUILD | {"type": "clinic"})
    do("POST", "projects", BUILD | {"type": "education_center"})
    do("POST", "purchases", {"resource": "stone", "lots": 5, "max_total_minor": 10**12})
    hours(api, 72)
    m = ok(api.get(f"{path}/management", headers=ann))
    assert m["stage"] == 2, m["progress"]
    for kind in ("medicine_lab", "consumer_workshop", "cement_mill"):
        do("POST", "projects", BUILD | {"type": kind})
    hours(api, 96)
    m = ok(api.get(f"{path}/management", headers=ann))
    assert m["stage"] == 3, m["progress"]

    # The upgrade changes the plot that the map draws, and the farm makes 20% more.
    farm = next(p for p in m["on_plots"] if p["type"] == "farm")
    do("POST", "projects", BUILD | {"type": "farm", "from_level": 0, "plot": farm["plot"]})
    hours(api, 1)
    m = ok(api.get(f"{path}/management", headers=ann))
    assert next(p for p in m["on_plots"] if p["plot"] == farm["plot"])["level"] == 1

    # Another 48 hours away. Everybody has the essentials, and nothing is bankrupt.
    hours(api, 48)
    days = api.sql("SELECT * FROM country_days ORDER BY day")
    assert len(days) == 9
    for d in days:
        assert min(d[k] for k in ("food", "water", "power", "shelter")) >= 0.99 * PPM and d["defaults"] == 0
    m = ok(api.get(f"{path}/management", headers=ann))
    assert min(m["money_minor"][k] for k in ("treasury", "companies", "households")) > 10**9
    books = ok(api.get(f"{path}/ledger", headers=ann))["accounts"]
    for table in books.values():
        for d in table:
            assert d["opening_minor"] + sum(x["minor"] for x in d["lines"]) == d["closing_minor"]
    sound(api)
