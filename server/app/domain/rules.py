"""Versioned rule configuration.

Values under SPEC come from the V3 docs. ASSUMED values fill gaps the docs leave open; they are listed in
docs/STAGE0_ASSUMPTIONS.md and need owner review. Money is in minor units, goods in milli-lots, ratios in ppm.
"""

import hashlib
import json
from dataclasses import asdict, dataclass, field

PPM = 1_000_000
HOUR = 60
DAY = 1440
C = 100
LOT = 1000


@dataclass(frozen=True)
class Rules:
    version: str = "v3-stage0-1"

    # --- SPEC: charter, doc 15 section 3
    population: int = 1_000_000
    endowment: dict[str, int] = field(
        default_factory=lambda: {"gov": 120_000_000 * C, "firm": 60_000_000 * C, "home": 40_000_000 * C}
    )
    starter_buildings: dict[str, int] = field(
        default_factory=lambda: {
            "housing_district": 21,
            "farm": 10,
            "water_plant": 10,
            "renewable_power": 10,
            "warehouse": 3,
            "transport_terminal": 1,
            "clinic": 1,
            "education_center": 1,
        }
    )
    starter_goods: dict[str, int] = field(
        default_factory=lambda: {
            "food": 3000 * LOT,
            "timber": 500 * LOT,
            "stone": 800 * LOT,
            "steel": 250 * LOT,
            "cement": 400 * LOT,
            "machinery": 40 * LOT,
            "fuel": 100 * LOT,
            "medicine": 60 * LOT,
            "iron_ore": 100 * LOT,
        }
    )
    reserve_share: int = 100_000  # planetary reserve as a share of all charter money
    admin_posts: int = 14_000
    public_contract: int = 10_000 * C  # per day
    plots: int = 100

    # --- SPEC: daily economy, docs 02 and 15
    wage: int = 20 * C  # per post per day
    income_tax: int = 120_000
    income_tax_max: int = 250_000
    profit_tax: int = 150_000
    rent: int = 70  # per occupied bed per day
    discretionary_base: int = 100  # milli-lots per 1,000 citizens per day
    spoilage: int = 5_000  # food, per day
    price_step: int = 100_000
    price_floor: int = 500_000
    price_ceiling: int = 2_000_000
    level_output: tuple[int, ...] = (100, 120, 145)
    level_workers: tuple[int, ...] = (100, 110, 125)
    level_upkeep: tuple[int, ...] = (100, 115, 130)
    level_cost: tuple[int, ...] = (100, 35, 65)
    level_time: tuple[int, ...] = (100, 25, 40)
    upgrade_running: int = 80  # percent capacity while upgrading
    natural_recovery: int = 1_000  # pollution ppm per day

    # --- SPEC: construction, trade, credit
    crew: int = 1000
    crowding_free: int = 10
    crowding_step: int = 30_000
    crowding_max: int = 400_000
    match_fee: int = 10_000
    freight: int = 10 * C  # per lot per hub
    credit_share: int = 200_000
    credit_initial_cap: int = 5_000_000 * C
    credit_rate: int = 500  # per day, simple interest
    stale_minutes: int = 6 * HOUR

    # --- ASSUMED: see docs/STAGE0_ASSUMPTIONS.md
    contractor_share: int = PPM  # A1: contract margin paid to households; the rest goes to firms
    income_reference: int = 317  # A2: minor units per person per day
    price_low_cover: int = 1  # A3: days of stock below which prices rise
    price_high_cover: int = 45  # A3: days of stock above which prices fall
    dividend_share: int = 500_000  # A4
    dividend_floor_days: int = 10  # A4
    condition_step: int = 20_000  # A5: per day
    condition_floor: int = 200_000  # A5
    admin_plot_cost: int = 1_000 * C  # A6: per plot above 60, per day
    admin_free_plots: int = 60
    forest_regrowth: int = 200 * LOT  # A7: per day
    reserve_goods_share: int = 100_000  # A8
    reserve_markup: int = 1_500_000  # A8
    repay_share: int = 100_000  # A9: of treasury cash above the runway floor, per day

    # --- PROPOSED: defaults keep the approved behavior; see docs/STAGE0_PROPOSALS.md
    reserve_medicine_share: int = 100_000  # P1
    stage_demand: tuple[int, ...] = (PPM,) * 6  # P3: non-essential demand by civilization stage
    care_reach: int = 1  # P4: multiplies the people served by each clinic and school

    @property
    def hash(self) -> str:
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:12]


def flow(carry: dict[str, int], key: str, amount: int, per: int) -> int:
    """Round amount/per down and keep the exact remainder for next time. `per` must be constant for a key."""
    whole, carry[key] = divmod(carry.get(key, 0) + amount, per)
    return whole
