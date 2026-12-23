"""The National Development Index: doc 16 section 3, with decisions U2 and U3 of the Stage 4 plan.

Everything is counted in whole millionths, so the same data always gives exactly the same score.
"""

from . import review
from .rules import PPM

WEIGHTS = {  # percent
    "economy": 25,
    "welfare": 20,
    "technology": 15,
    "infrastructure": 15,
    "finance": 10,
    "diplomacy": 10,
    "environment": 5,
}
RESERVE = "reserve"


def _share(value: int, target: int) -> int:
    return min(PPM, max(0, value) * PPM // target) if target > 0 else PPM


def upgraded_kinds(c) -> int:
    return sum(levels[1] + levels[2] > 0 for levels in c.bld.values())


def contract_part(w, c) -> int:
    """Deliveries made of those agreed, times the share of the wanted number of different partners."""
    if not c.contracts_due:
        return 0
    held = review.held(w, c.id)
    partners = min(sum(p not in held for p in c.pacts), w.rules.score_contract_partners)
    return c.contracts_met * PPM // c.contracts_due * partners // w.rules.score_contract_partners


def parts(rules, population: int, day: dict) -> dict[str, int]:
    """Each dimension of one day, 0 to 1,000,000."""
    income = _share(day["gdp"], rules.score_gdp * population)
    burn = day["gov_cost"] - day["receipts"]
    runway = _share(day["gov"], burn * rules.score_cash_days)
    if day["receipts"]:
        debt = _share(day["debt_service"], day["receipts"])
    else:
        debt = PPM if day["debt_service"] else 0
    return {
        "economy": (70 * income + 30 * _share(day["employment"], rules.score_employment)) // 100,
        "welfare": day["welfare"],
        "technology": _share(day["tech"], rules.score_upgrades),
        "infrastructure": (
            100 * day["shelter"] + 25 * (day["water"] + day["power"]) + 50 * (PPM if day["handled"] else 0)
        )
        // 200,
        "finance": (60 * runway + 40 * (PPM - debt)) // 100,
        "diplomacy": (70 * day["contracts"] + 30 * _share(day["partners"], rules.score_partners)) // 100,
        "environment": day["environment"],
    }


def rate(w, c, day: dict) -> None:
    """Complete a daily report. A day that the country did not live through from midnight has no score."""
    day["tech"] = upgraded_kinds(c)
    day["partners"] = sum(p != RESERVE for p in c.partners)
    day["contracts"] = contract_part(w, c)
    whole = c.activated <= c.minute - 1440
    day["score"] = (
        sum(v * WEIGHTS[k] for k, v in parts(w.rules, c.population, day).items()) // 100 if whole else None
    )


def average(rules, history: list[dict]) -> int | None:
    """The mean of the last seven daily scores, or of fewer in a country's first week."""
    scores = [d["score"] for d in history[-rules.score_days :] if d["score"] is not None]
    return sum(scores) // len(scores) if scores else None
