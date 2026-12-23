"""Rankings and country profiles. Both are public, so they hold nothing about money or stock."""

import json
from uuid import UUID

from app.domain import season
from app.domain.errors import RuleError
from app.domain.rules import DAY, LOT, PPM, C
from app.domain.score import WEIGHTS
from app.repositories import planets

SHOW = {  # from the engine's whole numbers to what people read
    "overall": lambda v: round(v / 10_000, 2),
    "economy": lambda v: round(v / C),
    "trade": lambda v: round(v / LOT, 1),
    "technology": lambda v: round(v / PPM, 1),
    "welfare": lambda v: round(v / 10_000, 1),
    "environment": lambda v: round(v / 10_000, 1),
}


async def _lands(conn, planet_id: UUID) -> dict[str, dict]:
    rows = await conn.fetch(
        """SELECT c.id, c.slot, c.country_name, c.capital_name, c.flag, c.computer, u.name AS player
           FROM charters c LEFT JOIN users u ON u.id = c.owner_id
           WHERE c.planet_id = $1 AND c.country_name IS NOT NULL""",
        planet_id,
    )
    return {
        planets.country_id(r["slot"]): {
            "slot": r["slot"],
            "name": r["country_name"],
            "capital": r["capital_name"],
            "flag": json.loads(r["flag"]),
            "computer": r["computer"],
            "player": r["player"],
        }
        for r in rows
    }


def _row(r: dict) -> dict:
    return {
        "eligible": r["eligible"],
        "scored_days": r["days"],
        "values": {k: None if v is None else SHOW[k](v) for k, v in r["values"].items()},
        "places": r["places"],
        "parts": r["parts"] and {k: round(v / 10_000, 1) for k, v in r["parts"].items()},
        "week_change": None if r["change"] is None else round(r["change"] / 10_000, 2),
    }


async def rankings(conn, planet_id: UUID) -> dict:
    if not await conn.fetchval("SELECT count(*) FROM planets WHERE id = $1", planet_id):
        raise RuleError("NOT_FOUND", "There is no such planet.")
    w = await planets.latest(conn, planet_id)
    lands, rows, r = await _lands(conn, planet_id), season.table(w), w.rules
    running, left = season.number(r, w.minute)
    starts = (0, *r.divisions)
    return {
        "season": {"number": running, "days_left": left, "days": r.season_days},
        "day": w.minute // DAY + 1,
        "score_version": r.version,
        "weights": WEIGHTS,
        "score_days": r.score_days,
        "award_players": r.award_players,
        "divisions": [
            {
                "name": title,
                "from_day": starts[n],
                "to_day": r.divisions[n] - 1 if n < len(r.divisions) else None,
                "players": sum(x["eligible"] and x["division"] == n for x in rows),
                "countries": sorted(
                    (lands[x["id"]] | _row(x) for x in rows if x["division"] == n),
                    key=lambda x: (x["values"]["overall"] is None, -(x["values"]["overall"] or 0), x["slot"]),
                ),
            }
            for n, title in enumerate(season.DIVISIONS)
        ],
    }


async def profile(conn, planet_id: UUID, slot: int) -> dict:
    lands = await _lands(conn, planet_id)
    cid = planets.country_id(slot)
    if cid not in lands:
        raise RuleError("NOT_FOUND", "There is no such country.")
    w = await planets.latest(conn, planet_id)
    c = w.countries[cid]
    book = c.heritage or {"records": {}, "story": [], "medals": []}
    scale = {"score": 10_000, "gdp": C, "welfare": 10_000}
    return lands[cid] | {
        "stage": c.stage,
        "founded_day": c.activated // DAY + 1,
        "division": season.DIVISIONS[season.division(w.rules, c, w.minute)],
        "standing": _row(next(r for r in season.table(w) if r["id"] == cid)),
        "records": {
            k: {"value": round(book["records"][k][0] / per, 1), "day": book["records"][k][1]}
            for k, per in scale.items()
            if k in book["records"]
        },
        "story": book["story"],
        "medals": book["medals"],
        "contracts": {"due": c.contracts_due, "met": c.contracts_met, "partners": len(c.pacts)},
    }
