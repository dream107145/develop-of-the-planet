from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import pytest
from app.domain.geography import AREA_TOLERANCE, generate_map
from app.domain.rules import Rules

KINDS = ["forest", "fuel", "iron", "stone"]


def make(seed, slots=48):
    return generate_map(seed, slots, KINDS, Rules().deposit_types)


@pytest.fixture(scope="module")
def maps():
    with ProcessPoolExecutor(4) as pool:
        return list(pool.map(make, range(12)))


def test_the_same_seed_gives_the_same_map_in_another_process(maps):
    assert make(5) == maps[5] and maps[5] != maps[6]


def test_every_planet_has_48_countries_of_equal_size(maps):
    for m in maps:
        areas = [s.area for s in m.sites]
        mean = sum(areas) / len(areas)
        assert len(areas) == 48 and all(abs(a - mean) <= AREA_TOLERANCE * mean for a in areas)
        assert all(0 < x < m.width and 0 < y < m.height for s in m.sites for x, y in s.border)


def test_locations_are_fair(maps):
    for m in maps:
        assert set(Counter(s.profile for s in m.sites).values()) == {16}
        assert set(Counter(s.deposits for s in m.sites).values()) == {12}
        for profile in ("plains", "mountain", "coast"):
            assert set(Counter(s.deposits for s in m.sites if s.profile == profile).values()) == {4}
        places = Counter(s.position for s in m.sites)
        assert len(places) == 19 and set(places.values()) <= {2, 3}


def test_names_neighbors_and_places_make_sense(maps):
    for m in maps:
        assert len({s.name for s in m.sites}) == 48
        for s in m.sites:
            assert s.coastal or s.profile != "coast"
            assert all(s.slot in m.sites[n].neighbors for n in s.neighbors)
            assert set(s.deposit_places) == set(s.deposits)
            assert len({s.center, *s.deposit_places.values()}) == 4


@pytest.mark.parametrize("slots", [3, 6, 20])
def test_small_planets_work_too(slots):
    assert len(make(1, slots).sites) == slots
