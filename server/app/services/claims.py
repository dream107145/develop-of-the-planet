"""Claiming a country: one transaction that gives it an owner and releases its starting package once."""

import json
import re
from datetime import UTC, datetime
from uuid import UUID

import asyncpg

from app.content import load_catalog
from app.domain.errors import RuleError
from app.repositories.planet_store import PlanetStore
from app.repositories.planets import country_id
from app.services.accounts import clean_name
from app.services.planet_time import minute_at

PATTERNS = ("bands", "columns", "cross", "diagonal", "plain")
EMBLEMS = ("none", "star", "sun", "compass", "tree", "mountain", "wave")
FOCUSES = ("food", "industry", "trade")  # suggests goals only; it gives no bonus


def clean_flag(flag: dict) -> dict:
    colors = [str(c).lower() for c in flag.get("colors", [])]
    good = len(colors) == 3 and all(re.fullmatch("#[0-9a-f]{6}", c) for c in colors)
    if not good or flag.get("pattern") not in PATTERNS or flag.get("emblem") not in EMBLEMS:
        raise RuleError("INVALID_REQUEST", "That flag is not valid.")
    return {"pattern": flag["pattern"], "colors": colors, "emblem": flag["emblem"]}


async def claim(
    conn, user_id: UUID, planet_id: UUID, slot: int, key: str, name: str, capital: str, flag: dict, focus: str
) -> UUID:
    """Returns the country's id. Repeating the same request with the same key returns the same id."""
    name, capital, flag = clean_name(name), clean_name(capital), clean_flag(flag)
    if focus not in FOCUSES:
        raise RuleError("INVALID_REQUEST", "That focus does not exist.")
    async with conn.transaction():
        # Everyone who changes this planet waits here, so the checks below cannot go out of date.
        planet = await conn.fetchrow(
            """SELECT p.minute, p.started_at, p.speed, r.config::json ->> 'stale_minutes' AS stale
               FROM planets p JOIN rule_sets r ON r.hash = p.rules_hash WHERE p.id = $1
               AND p.practice_user IS NULL FOR UPDATE OF p""",
            planet_id,
        )
        if planet is None:
            raise RuleError("NOT_FOUND", "There is no such planet.")
        mine = await conn.fetchrow(
            "SELECT id, slot, claim_key FROM charters WHERE planet_id = $1 AND owner_id = $2",
            planet_id,
            user_id,
        )
        if mine:
            if (mine["slot"], mine["claim_key"]) == (slot, key):
                return mine["id"]
            raise RuleError("DUPLICATE_CHARTER", "You already lead a country on this planet.")
        land = await conn.fetchrow(
            "SELECT * FROM charters WHERE planet_id = $1 AND slot = $2", planet_id, slot
        )
        if land is None:
            raise RuleError("NOT_FOUND", "There is no such country.")
        if land["country_name"]:
            raise RuleError("CHARTER_UNAVAILABLE", "This country already has a president.")
        if minute_at(planet, datetime.now(UTC)) - planet["minute"] > 60 + int(planet["stale"]):
            raise RuleError("CONFLICT", "The planet is catching up after a pause. Please try again soon.")
        try:
            await conn.execute(
                """UPDATE charters SET owner_id = $2, country_name = $3, capital_name = $4, flag = $5,
                                       focus = $6, claim_key = $7, claimed_at = now() WHERE id = $1""",
                land["id"],
                user_id,
                name,
                capital,
                json.dumps(flag),
                focus,
                key,
            )
        except asyncpg.UniqueViolationError:
            raise RuleError("CONFLICT", "Another country already has that name.") from None
        store = await PlanetStore.load(conn, planet_id, load_catalog())
        store.world.activate(
            slot, country_id(slot), json.loads(land["quality"]), land["position"], tuple(land["deposits"])
        )
        await store.save(conn)
        return land["id"]
