"""Validated, immutable building and resource definitions (doc 15, 18, 19)."""

from dataclasses import dataclass
from decimal import Decimal

from .errors import RuleError

CAPACITY_OUTPUTS = {"beds", "storage_lots", "handling_lots", "health_coverage", "education_coverage"}


@dataclass(frozen=True)
class Resource:
    id: str
    kind: str
    price: int  # reference price, minor units per lot

    @property
    def storable(self) -> bool:
        return self.kind != "network_flow"


@dataclass(frozen=True)
class Building:
    id: str
    stage: int
    owner: str  # "firm" or "gov"
    plots: int
    cost: int  # minor units, materials and labor included
    hours: int
    workers: int
    upkeep: int  # minor units per day
    materials: dict[str, int]  # milli-lots
    inputs: dict[str, int]  # milli-lots per day
    deposits: dict[str, int]  # milli-lots per day
    outputs: dict[str, int]  # milli-lots per day
    capacity: dict[str, int]  # beds, people, or whole lots
    pollution: int


@dataclass(frozen=True)
class Catalog:
    resources: dict[str, Resource]
    buildings: dict[str, Building]

    def building(self, bid: str) -> Building:
        if bid not in self.buildings:
            raise RuleError("UNKNOWN_BUILDING", bid)
        return self.buildings[bid]


def _scaled(value, factor: int, where: str) -> int:
    number = Decimal(str(value)) * factor
    if not number.is_finite() or number != int(number) or number < 0:
        raise RuleError("INVALID_UNIT", f"{where}={value}")
    return int(number)


def _unique(rows: list[dict]) -> None:
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise RuleError("DUPLICATE_ID", str(sorted(i for i in set(ids) if ids.count(i) > 1)))


def parse_catalog(
    resource_rows: list[dict], building_rows: list[dict], phase: str = "economic_core"
) -> Catalog:
    """Build the catalog for one release phase, rejecting unknown IDs and values finer than one milli-lot."""
    _unique(resource_rows)
    _unique(building_rows)
    resources = {
        r["id"]: Resource(r["id"], r["kind"], _scaled(r["reference_c_per_lot"], 100, r["id"]))
        for r in resource_rows
    }
    buildings = {}
    for row in building_rows:
        if row["phase"] != phase:
            continue
        bid = row["id"]
        inputs, deposits, outputs, capacity = {}, {}, {}, {}
        for key, value in row["inputs_per_day"].items():
            if key in resources:
                inputs[key] = _scaled(value, 1000, bid)
            elif key.endswith("_deposit"):
                deposits[key.removesuffix("_deposit")] = _scaled(value, 1000, bid)
            else:
                raise RuleError("UNKNOWN_RESOURCE", f"{bid} input {key}")
        for key, value in row["outputs_or_capacity"].items():
            if key in resources:
                outputs[key] = _scaled(value, 1000, bid)
            elif key in CAPACITY_OUTPUTS:
                capacity[key] = _scaled(value, 1, bid)
            else:
                raise RuleError("UNKNOWN_RESOURCE", f"{bid} output {key}")
        for key in row["construction_material_lots"]:
            if key not in resources or not resources[key].storable:
                raise RuleError("UNKNOWN_RESOURCE", f"{bid} material {key}")
        buildings[bid] = Building(
            id=bid,
            stage=row["minimum_civilization_stage"],
            owner={"enterprise": "firm", "public": "gov"}[row["owner_type"]],
            plots=row["footprint_plots"],
            cost=_scaled(row["construction_cost_c"], 100, bid),
            hours=_scaled(row["construction_hours"], 1, bid),
            workers=_scaled(row["worker_posts"], 1, bid),
            upkeep=_scaled(row["upkeep_c_day"], 100, bid),
            materials={k: _scaled(v, 1000, bid) for k, v in row["construction_material_lots"].items()},
            inputs=inputs,
            deposits=deposits,
            outputs=outputs,
            capacity=capacity,
            pollution=_scaled(row["pollution_weight_per_fully_utilized_day"], 1, bid),
        )
    return Catalog(resources, buildings)
