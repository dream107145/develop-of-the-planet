"""What a player sees of their own country. Every number comes from the saved simulation."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

from app.content import load_catalog
from app.domain import economy
from app.domain.errors import RuleError
from app.domain.rules import DAY, HOUR, LOT, PPM, Rules
from app.repositories.planets import country_id
from app.services.planet_time import moment_of

ESSENTIALS = ("water", "food", "shelter", "power")
SERVICES = ("health", "education", "employment", "environment")


async def my_countries(conn, user_id: UUID) -> list[dict]:
    rows = await conn.fetch(
        """SELECT c.id, c.planet_id, c.slot, c.country_name AS name, c.flag, p.name AS planet
           FROM charters c JOIN planets p ON p.id = c.planet_id
           WHERE c.owner_id = $1 AND p.practice_user IS NULL ORDER BY c.claimed_at""",
        user_id,
    )
    return [dict(r) | {"flag": json.loads(r["flag"])} for r in rows]


async def dashboard(conn, user_id: UUID, charter_id: UUID) -> dict:
    # One snapshot, so that no number comes from a newer hour than the others.
    async with conn.transaction(isolation="repeatable_read", readonly=True):
        return await _dashboard(conn, user_id, charter_id)


async def _dashboard(conn, user_id: UUID, charter_id: UUID) -> dict:
    land = await conn.fetchrow(
        """SELECT c.*, p.name AS planet, p.minute, p.version, p.started_at, p.speed, p.practice_user,
                  r.config::text AS config
           FROM charters c JOIN planets p ON p.id = c.planet_id JOIN rule_sets r ON r.hash = p.rules_hash
           WHERE c.id = $1""",
        charter_id,
    )
    if land is None:
        raise RuleError("NOT_FOUND", "There is no such country.")
    if land["owner_id"] != user_id:
        raise RuleError("FORBIDDEN", "Only the president of this country can see this.")
    planet_id, cid = land["planet_id"], country_id(land["slot"])
    c = await conn.fetchrow("SELECT * FROM countries WHERE planet_id = $1 AND id = $2", planet_id, cid)
    balances = await conn.fetch(
        "SELECT name, balance FROM accounts WHERE planet_id = $1 AND name = ANY($2)",
        planet_id,
        [f"{cid}:{a}" for a in ("gov", "firm", "home")],
    )
    stock = await conn.fetch(
        """SELECT resource, sum(available + reserved)::bigint AS qty FROM inventories
           WHERE planet_id = $1 AND actor = ANY($2) GROUP BY resource ORDER BY resource""",
        planet_id,
        [f"{cid}:firm", f"{cid}:gov"],
    )
    buildings = await conn.fetch(
        """SELECT type, levels, upgrading FROM country_buildings
           WHERE planet_id = $1 AND country_id = $2 AND levels IS NOT NULL ORDER BY type""",
        planet_id,
        cid,
    )
    days = await conn.fetch(
        """SELECT day, food, water, power, shelter, health, education, employment, environment, welfare, gdp,
                  gov, firm, home, profit, gov_cost, receipts, defaults
           FROM country_days WHERE planet_id = $1 AND country_id = $2 ORDER BY day DESC LIMIT 30""",
        planet_id,
        cid,
    )
    money = {r["name"].split(":")[1]: r["balance"] for r in balances}
    goods = {r["resource"]: r["qty"] for r in stock}
    today, last = json.loads(c["day"]), dict(days[0]) if days else None
    needs = {k: _essential(today, last, k) for k in ESSENTIALS}
    needs |= {k: last[k] if last else None for k in SERVICES}
    config = {k: tuple(v) if isinstance(v, list) else v for k, v in json.loads(land["config"]).items()}
    catalog = load_catalog()
    world = SimpleNamespace(rules=Rules(**config), catalog=catalog)
    built = SimpleNamespace(
        bld={b["type"]: b["levels"] for b in buildings},
        upgrading={b["type"]: b["upgrading"] for b in buildings if b["upgrading"]},
    )
    food_days = goods.get("food", 0) / c["population"]  # one lot feeds 1,000 people for a day
    hour_end = moment_of(land, land["minute"] + HOUR)
    now = datetime.now(UTC)
    return {
        "planet": {
            "id": planet_id,
            "name": land["planet"],
            "version": land["version"],
            "day": land["minute"] // DAY + 1,
            "hour": land["minute"] % DAY // HOUR,
            "as_of": moment_of(land, land["minute"]),
            "next_update": hour_end,
            "server_time": now,
            "speed": land["speed"],
            "practice": land["practice_user"] is not None,
            "behind_minutes": max(0, int((now - hour_end).total_seconds() // 60)),
        },
        "country": {
            "id": charter_id,
            "slot": land["slot"],
            "name": land["country_name"],
            "capital": land["capital_name"],
            "flag": json.loads(land["flag"]),
            "focus": land["focus"],
            "land_name": land["land_name"],
            "profile": land["profile"],
            "deposits": land["deposits"],
            "population": c["population"],
            "stage": c["stage"],
            "income_tax_percent": c["income_tax"] * 100 / PPM,
            "claimed_at": land["claimed_at"],
        },
        "money_minor": {
            "treasury": money["gov"],
            "companies": money["firm"],
            "households": money["home"],
            "public_debt": c["debt"],
        },
        "needs_percent": {k: None if v is None else round(v * 100 / PPM, 1) for k, v in needs.items()},
        "welfare": round(last["welfare"] * 100 / PPM, 1) if last else None,
        "food_reserve_days": round(food_days, 1),
        "stock_lots": {k: v / LOT for k, v in goods.items()},
        "storage_lots": {
            "used": sum(goods.values()) / LOT,
            "capacity": economy.storage_capacity(world, built) / LOT,
        },
        "buildings": [
            {"type": b["type"], "name": catalog_name(b["type"]), "count": sum(b["levels"])}
            for b in buildings
            if sum(b["levels"])
        ],
        "briefing": _briefing(last, needs, food_days, money),
        "days": [
            {
                "day": d["day"],
                "welfare": round(d["welfare"] * 100 / PPM, 1),
                "gdp_minor": d["gdp"],
                "treasury_minor": d["gov"],
                "companies_minor": d["firm"],
                "households_minor": d["home"],
                "company_profit_minor": d["profit"],
                "treasury_change_minor": d["receipts"] - d["gov_cost"],
            }
            for d in reversed(days)
        ],
    }


def catalog_name(building: str) -> str:
    return building.replace("_", " ").capitalize()


def _essential(today: dict, last: dict | None, need: str) -> int | None:
    """Share of a need met so far today, or yesterday if today has not started, or None before any data."""
    wanted = today.get(f"want:{need}", 0)
    if wanted:
        return min(PPM, today.get(f"got:{need}", 0) * PPM // wanted)
    return last[need] if last else None


def _briefing(last: dict | None, needs: dict, food_days: float, money: dict) -> list[dict]:
    """The three most pressing facts, worst first. Facts only: no forecasts."""
    notes = []

    def note(level: str, text: str, about: str | None = None) -> None:
        notes.append({"level": level, "text": text, "about": about})

    for need in ESSENTIALS:
        if needs[need] is not None and needs[need] < 900_000:
            note("critical", f"Only {needs[need] / 10_000:.0f}% of the need for {need} is being met.", need)
    if food_days < 3:
        note(
            "warning" if food_days >= 1 else "critical",
            f"The food reserve lasts {food_days:.1f} days.",
            "food",
        )
    if last is None:
        note("info", "The first daily report arrives at the end of the first full day.")
        return _worst(notes)
    if last["defaults"]:
        note("critical", "The treasury has missed a debt payment.")
    if last["profit"] < 0:
        # A loss is a warning only if a year like this would use up the money.
        level = "warning" if -last["profit"] * 365 > money["firm"] else "info"
        note(level, f"Companies lost {-last['profit'] / 100:,.0f} C yesterday.")
    if last["receipts"] < last["gov_cost"]:
        change = (last["gov_cost"] - last["receipts"]) / 100
        level = "warning" if change * 100 * 365 > money["gov"] else "info"
        note(level, f"The treasury spent {change:,.0f} C more than it received yesterday.")
    for need, place in (("health", "Clinics"), ("education", "Schools")):
        if last[need] < 500_000:
            note("info", f"{place} serve {last[need] / 10_000:.0f}% of the people.")
    return _worst(notes)


def _worst(notes: list[dict]) -> list[dict]:
    return sorted(notes, key=lambda n: ("critical", "warning", "info").index(n["level"]))[:3]
