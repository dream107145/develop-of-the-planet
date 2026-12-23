from app.content import load_catalog
from app.domain.rules import DAY, LOT, Rules
from app.domain.world import World


def world(countries=1, slots=None, rules=None, journal=False, **kw):
    w = World(rules or Rules(), load_catalog(), slots or countries, journal=journal, **kw)
    for i in range(countries):
        w.activate(i, f"c{i}", position=i * 3)
    return w


def give(w, cid, res, lots):
    """Test-only stock, recorded as an explicit source so conservation still holds."""
    w.goods.add(f"{cid}:firm", res, lots * LOT, "test")


__all__ = ["DAY", "LOT", "give", "world"]
