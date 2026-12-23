"""The autopilot's settings as the president sees them."""

from uuid import UUID

from app.domain import autopilot, economy
from app.domain.rules import DAY, HOUR, LOT
from app.repositories import planets
from app.services.commands import OWNER, own_country

ACTOR = {v: k for k, v in OWNER.items()}


async def view(conn, user_id: UUID, charter_id: UUID) -> dict:
    planet_id, cid = await own_country(conn, user_id, charter_id)
    w = await planets.latest(conn, planet_id)
    c = w.countries[cid]
    building = {"on": True, "pause_without_materials": True, "plan": [], "plan_cap_minor": 0}
    return describe(w, c) | {
        "suggestion": building | {"rules": [_rule(w, x) for x in autopilot.suggest(w, c)]},
        "days": w.rules.autopilot_days,
        "most_rules": autopilot.MOST_RULES,
        "most_steps": autopilot.MOST_STEPS,
        "storage_lots": economy.storage_capacity(w, c) / LOT,
    }


def describe(w, c) -> dict:
    auto = autopilot.settings(c)
    today, spent = auto["plan_day"]
    return {
        "on": bool(auto["until"]),
        "hours_left": max(0, auto["until"] - w.minute) // HOUR,
        "rules": [_rule(w, x) for x in auto["rules"]],
        "pause_without_materials": auto["pause"],
        "paused": sorted(auto["paused"]),
        "plan": [
            {
                "type": x["type"],
                "from_level": x["from_level"],
                "max_price_minor": x["price"],
                "problem": x["problem"] or None,
            }
            for x in auto["plan"]
        ],
        "plan_cap_minor": auto["plan_cap"],
        "plan_spent_minor": spent if today == w.minute // DAY else 0,
    }


def _rule(w, x: dict) -> dict:
    out = {"kind": x["kind"], "resource": x["res"], "price_minor": x["price"], "low_lots": x["low"] / LOT}
    out["problem"] = x.get("problem") or None
    if x["kind"] == "sell":
        return out
    return out | {
        "high_lots": x["high"] / LOT,
        "cap_minor": x["cap"],
        "payer": OWNER[x["actor"]],
        "reserve": x["reserve"],
        "spent_minor": x.get("spent", 0) if x.get("day") == w.minute // DAY else 0,
    }


def args(on: bool, rules: list[dict], pause: bool, plan: list[dict], plan_cap: int) -> dict:
    """From the request to the command."""
    return {
        "on": on,
        "rules": [
            {
                "kind": x["kind"],
                "res": x["resource"],
                "price": x["price_minor"],
                "low": round(x["low_lots"] * LOT),
                "high": round(x["high_lots"] * LOT),
                "cap": x["cap_minor"],
                "actor": ACTOR[x["payer"]],
                "reserve": x["reserve"],
            }
            for x in rules
        ],
        "pause": pause,
        "plan": [
            {"type": x["type"], "from_level": x["from_level"], "price": x["max_price_minor"]} for x in plan
        ],
        "plan_cap": plan_cap,
    }
