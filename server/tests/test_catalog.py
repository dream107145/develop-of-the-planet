import copy
import json

import pytest
from app.content import CATALOG_DIR, load_catalog
from app.domain.catalog import parse_catalog
from app.domain.errors import RuleError


def rows():
    return [
        json.loads((CATALOG_DIR / n).read_text(encoding="utf-8"))
        for n in ("resources.json", "buildings.json")
    ]


def test_core_catalog_loads_with_integer_units():
    cat = load_catalog()
    assert len(cat.resources) == 24
    assert len(cat.buildings) == 17
    steel = cat.building("steel_mill")
    assert steel.cost == 300_000_000 and steel.hours == 10 and steel.workers == 6000
    assert steel.inputs == {"iron_ore": 80_000, "fuel": 20_000, "water": 5_000, "power": 20_000}
    assert steel.outputs == {"steel": 40_000}
    assert cat.building("housing_district").inputs["water"] == 500
    assert cat.building("iron_mine").deposits == {"iron": 100_000}


@pytest.mark.parametrize("field", ["inputs_per_day", "outputs_or_capacity", "construction_material_lots"])
def test_unknown_ids_are_rejected(field):
    res, bld = copy.deepcopy(rows())
    bld[0][field]["unobtainium"] = "1"
    with pytest.raises(RuleError, match="UNKNOWN_RESOURCE"):
        parse_catalog(res, bld)


def test_duplicate_and_too_fine_values_are_rejected():
    res, bld = copy.deepcopy(rows())
    with pytest.raises(RuleError, match="DUPLICATE_ID"):
        parse_catalog(res, bld + [bld[0]])
    bld[0]["inputs_per_day"]["water"] = "0.0005"
    with pytest.raises(RuleError, match="INVALID_UNIT"):
        parse_catalog(res, bld)


def test_unknown_building_lookup():
    with pytest.raises(RuleError, match="UNKNOWN_BUILDING"):
        load_catalog().building("coal_mine")
