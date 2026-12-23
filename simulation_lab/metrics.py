"""National Development Index, doc 16 section 3, from daily snapshots."""

from app.domain.rules import PPM, C


def ndi(w, c) -> float:
    days = c.history[-7:]
    if not days:
        return 0.0
    return sum(_day(w, c, d) for d in days) / len(days)


def _day(w, c, d) -> float:
    def clip(x: float) -> float:
        return 100 * min(1.0, max(0.0, x))

    economy = 0.7 * clip(d["gdp"] / (5 * C * c.population)) + 0.3 * clip(d["employment"] / PPM / 0.70)
    technology = clip(c.upgrades / 5)
    housing = d["shelter"] / PPM
    utilities = (d["water"] + d["power"]) / 2 / PPM
    logistics = 1.0 if d["handled"] else 0.0
    infrastructure = 100 * (0.5 * housing + 0.25 * utilities + 0.25 * logistics)
    runway = d["gov"] / max(1, d["gov_cost"] - d["receipts"]) if d["gov_cost"] > d["receipts"] else 10
    service = d["debt_service"] / d["receipts"] if d["receipts"] else float(d["debt_service"] > 0)
    finance = 0.6 * clip(runway / 10) + 0.4 * clip(1 - service)
    diplomacy = 0.3 * clip(len(c.partners) / 5)  # Stage 0 has no contracts, so the 70% contract part is zero
    return (
        0.25 * economy
        + 0.20 * d["welfare"] / PPM * 100
        + 0.15 * technology
        + 0.15 * infrastructure
        + 0.10 * finance
        + 0.10 * diplomacy
        + 0.05 * d["environment"] / PPM * 100
    )
