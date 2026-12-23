"""The tutorial's practice planet: small, private, with time that moves when the player says so.

It lives in the same tables as real planets, so every screen and rule works on it. The clock and all lists
leave it out, and it is deleted as a whole.
"""

import json
from uuid import UUID

from app.content import load_catalog
from app.domain import agents, layout
from app.domain.errors import RuleError
from app.domain.rules import DAY, HOUR, LOT
from app.repositories import planets as shared
from app.repositories.planet_store import PlanetStore
from app.repositories.planets import country_id
from app.services.planets import create_planet

SLOTS, SEED = 6, 4  # the same planet for everyone, so the tutorial always works the same
MOST_DAYS = 30
KEEP = "7 days"
FLAG = {"pattern": "bands", "colors": ["#2c5f9e", "#ffffff", "#ecd09a"], "emblem": "compass"}
READ = (1, 3)  # steps that are done by looking at something
LAST = 5
TABLES = (  # in an order that respects the references between them
    "ledger_postings ledger_transactions deals reviews trades commands planet_hours country_days contracts "
    "orders shipments projects country_buildings country_prices country_deposits accounts inventories "
    "goods_flows charters planet_maps countries"
).split()


async def start(conn, user_id: UUID) -> dict:
    """A new practice planet. An earlier one of this player is thrown away."""
    async with conn.transaction():
        await conn.execute("SELECT FROM users WHERE id = $1 FOR UPDATE", user_id)  # one at a time
        await _delete(conn, user_id)
        planet_id = await create_planet(conn, "Practice planet", SEED, SLOTS)
        await conn.execute(
            "UPDATE planets SET practice_user = $2, practice_step = 1 WHERE id = $1", planet_id, user_id
        )
        store = await PlanetStore.load(conn, planet_id, load_catalog())
        w = store.world
        for land in await conn.fetch("SELECT * FROM charters WHERE planet_id = $1 ORDER BY slot", planet_id):
            slot, mine = land["slot"], land["slot"] == 0
            name = "Your practice country" if mine else land["land_name"]
            await conn.execute(
                """UPDATE charters SET owner_id = $2, computer = $3, country_name = $4, capital_name = $5,
                          flag = $6, focus = 'food', claim_key = 'practice', claimed_at = now()
                   WHERE id = $1""",
                land["id"],
                user_id if mine else None,
                not mine,
                name,
                "Port Haven" if mine else f"{name} City",
                json.dumps(FLAG if mine else FLAG | {"colors": ["#8a94a3", "#ffffff", "#ffffff"]}),
            )
            c = w.activate(
                slot, country_id(slot), json.loads(land["quality"]), land["position"], tuple(land["deposits"])
            )
            if not mine:
                agents.appoint(w, c, list(agents.STRATEGIES)[slot % len(agents.STRATEGIES)])
        w.run_until(DAY)  # so that there is a first daily report to read
        _prepare(w)
        await store.save(conn)
        await _set_time(conn, planet_id, w.minute)
    return await state(conn, user_id)


def _prepare(w) -> None:
    """A workshop without fuel, and a neighbor who sells some."""
    mine = w.countries[country_id(0)]
    mine.stage = 2
    mine.bld["consumer_workshop"] = [1, 0, 0]
    mine.plots[str(layout.first_free(w, mine))] = ["consumer_workshop", 0, 0]
    w.goods.remove(mine.acct("firm"), "fuel", w.goods.have(mine.acct("firm"), "fuel"), "practice")
    _offer_fuel(w)


def _offer_fuel(w) -> None:
    """There is always fuel for sale until the player has bought some, whatever the neighbors buy."""
    neighbor = w.countries[country_id(1)]
    if any(o.res == "fuel" and o.side == "sell" and o.cid != country_id(0) for o in w.orders):
        return
    w.goods.add(neighbor.acct("firm"), "fuel", 60 * LOT, "practice")
    price = w.catalog.resources["fuel"].price
    w.submit(
        "practice",
        neighbor.id,
        "order",
        actor="firm",
        res="fuel",
        side="sell",
        price=price,
        qty=60 * LOT,
        hours=168,
    )


async def _set_time(conn, planet_id: UUID, minute: int) -> None:
    """The planet's time is always up to date: it only moves when the player moves it."""
    await conn.execute(
        "UPDATE planets SET started_at = now() - make_interval(mins => $2) WHERE id = $1", planet_id, minute
    )


async def state(conn, user_id: UUID) -> dict | None:
    """Where the player is in the tutorial, or None without a practice planet."""
    row = await conn.fetchrow(
        """SELECT p.id, p.name AS planet, p.practice_step, c.id AS country, c.slot, c.country_name, c.flag
           FROM planets p JOIN charters c ON c.planet_id = p.id AND c.owner_id = p.practice_user
           WHERE p.practice_user = $1""",
        user_id,
    )
    if row is None:
        return None
    w = await shared.latest(conn, row["id"])
    c, step = w.countries[country_id(row["slot"])], row["practice_step"]
    while step <= LAST and _done(w, c, step):
        step += 1
    if step != row["practice_step"]:
        await conn.execute(
            "UPDATE planets SET practice_step = greatest(practice_step, $2) WHERE id = $1", row["id"], step
        )
    if step > LAST:
        await conn.execute(
            "UPDATE users SET practiced_at = coalesce(practiced_at, now()) WHERE id = $1", user_id
        )
    return {
        "step": step,
        "steps": LAST,
        "finished": step > LAST,
        "days_left": MOST_DAYS - w.minute // DAY,
        "building": any(p.type == "farm" for p in c.projects),
        "on_the_way": _on_the_way(w, c),
        "country": {
            "id": row["country"],
            "planet_id": row["id"],
            "planet": row["planet"],
            "slot": row["slot"],
            "name": row["country_name"],
            "flag": json.loads(row["flag"]),
            "practice": True,
        },
    }


def _on_the_way(w, c) -> bool:
    return any(s.buyer == c.id and s.res == "fuel" for s in w.shipments)


def _done(w, c, step: int) -> bool:
    match step:
        case 2:
            return c.completed > 0
        case 4:
            return c.trades > 0 and w.goods.have(c.acct("firm"), "fuel") > 0
        case 5:
            return bool(c.autopilot.get("until"))
    return False


async def _mine(conn, user_id: UUID) -> UUID:
    planet_id = await conn.fetchval("SELECT id FROM planets WHERE practice_user = $1 FOR UPDATE", user_id)
    if planet_id is None:
        raise RuleError("NOT_FOUND", "You have no practice planet.")
    return planet_id


async def read(conn, user_id: UUID, step: int) -> dict:
    """The player has looked at what this step shows. Repeating it changes nothing."""
    async with conn.transaction():
        planet_id = await _mine(conn, user_id)
        if step in READ:
            await conn.execute(
                "UPDATE planets SET practice_step = $2 + 1 WHERE id = $1 AND practice_step = $2",
                planet_id,
                step,
            )
        return await state(conn, user_id)


async def advance(conn, user_id: UUID, hours: int) -> dict:
    async with conn.transaction():
        planet_id = await _mine(conn, user_id)
        store = await PlanetStore.load(conn, planet_id, load_catalog())
        target = store.world.minute + hours * HOUR
        if target > MOST_DAYS * DAY:
            raise RuleError("OVER_CAP", f"The practice planet lasts {MOST_DAYS} days. You can start again.")
        w = store.world
        c = w.countries[country_id(0)]
        coming = _on_the_way(w, c)
        w.run_until(target)
        step = await conn.fetchval("SELECT practice_step FROM planets WHERE id = $1", planet_id)
        if step == 4 and coming and not _on_the_way(w, c) and c.trades > 0:
            step = 5  # it arrived, even if the workshop has used it up since
            await conn.execute("UPDATE planets SET practice_step = $2 WHERE id = $1", planet_id, step)
        if step <= 4:
            _offer_fuel(w)
        await store.save(conn)
        await _set_time(conn, planet_id, target)
    shared.remember(store)
    return await state(conn, user_id)


async def leave(conn, user_id: UUID) -> None:
    async with conn.transaction():
        await _delete(conn, user_id)


async def _delete(conn, user_id: UUID) -> None:
    """This player's practice planet, and any that others have left behind long ago."""
    gone = await conn.fetch(
        f"""SELECT id FROM planets WHERE practice_user = $1
            OR (practice_user IS NOT NULL
                AND started_at < now() - interval '{MOST_DAYS} days' - interval '{KEEP}')
            FOR UPDATE SKIP LOCKED""",
        user_id,
    )
    for (planet_id,) in gone:
        await conn.execute(
            "DELETE FROM country_commands WHERE charter_id IN (SELECT id FROM charters WHERE planet_id = $1)",
            planet_id,
        )
        for table in TABLES:
            await conn.execute(f"DELETE FROM {table} WHERE planet_id = $1", planet_id)
        await conn.execute("DELETE FROM planets WHERE id = $1", planet_id)
        shared.forget(planet_id)
