"""A president's decisions. Each confirmed one is a single transaction; a preview changes nothing."""

import json
from datetime import UTC, datetime
from uuid import UUID

from app.content import load_catalog
from app.domain import construction, diagnosis, economy, layout, market, towns
from app.domain.errors import RuleError
from app.domain.geography import SCALE
from app.domain.rules import HOUR, LOT, PPM
from app.repositories.planet_store import PlanetStore
from app.repositories.planets import country_id, remember
from app.services.planet_time import minute_at

OWNER = {"firm": "companies", "gov": "treasury"}


async def own_country(conn, user_id: UUID, charter_id: UUID) -> tuple[UUID, str]:
    """The planet and simulation id of a country, if this user leads it."""
    land = await conn.fetchrow("SELECT planet_id, slot, owner_id FROM charters WHERE id = $1", charter_id)
    if land is None:
        raise RuleError("NOT_FOUND", "There is no such country.")
    if land["owner_id"] != user_id:
        raise RuleError("FORBIDDEN", "Only the president of this country can do this.")
    return land["planet_id"], country_id(land["slot"])


async def land_of(conn, charter_id: UUID) -> dict:
    """The country's land as players see it: its closed border, the capital and the deposit signs."""
    row = await conn.fetchrow(
        """SELECT ST_AsGeoJSON(border, 0) AS border, ST_X(center)::int AS x, ST_Y(center)::int AS y,
                  deposit_places, focus
           FROM charters WHERE id = $1""",
        charter_id,
    )
    return {
        "border": tuple((x * SCALE, y * SCALE) for x, y in json.loads(row["border"])["coordinates"][0]),
        "signs": tuple((x * SCALE, y * SCALE) for x, y in json.loads(row["deposit_places"]).values()),
        "center": (row["x"] * SCALE, row["y"] * SCALE),
        "focus": row["focus"],
    }


async def open_country(conn, user_id: UUID, charter_id: UUID):
    """Load the planet for reading. The copy may be changed freely, because nobody saves it."""
    async with conn.transaction(isolation="repeatable_read", readonly=True):
        planet_id, cid = await own_country(conn, user_id, charter_id)
        store = await PlanetStore.load(conn, planet_id, load_catalog())
        planet = await conn.fetchrow(
            "SELECT started_at, speed, practice_user FROM planets WHERE id = $1", planet_id
        )
    return store.world, store.world.countries[cid], _now(planet)


def _now(planet) -> int | None:
    """The planet minute it should be now, counted from the last full hour as the saved planet is.

    None on a practice planet, whose time only moves when the player says so.
    """
    if planet["practice_user"]:
        return None
    return int(minute_at(planet, datetime.now(UTC)) // HOUR) * HOUR


async def execute(
    conn, user_id: UUID, charter_id: UUID, key: str, command: str, args: dict, max_price: int | None = None
):
    """Apply a command to the running hour. The same key always gives the first answer, with one effect."""
    wanted = args | ({"max_price": max_price} if max_price is not None else {})
    async with conn.transaction():
        planet_id, cid = await own_country(conn, user_id, charter_id)
        # Everyone who changes this planet waits here, so the checks below cannot go out of date.
        planet = await conn.fetchrow(
            "SELECT started_at, speed, practice_user FROM planets WHERE id = $1 FOR UPDATE", planet_id
        )
        first = await conn.fetchrow(
            "SELECT command, args, result FROM country_commands WHERE charter_id = $1 AND key = $2",
            charter_id,
            key,
        )
        if first:
            if (first["command"], json.loads(first["args"])) != (command, wanted):
                raise RuleError("CONFLICT", "That request key was already used for something else.")
            return json.loads(first["result"])
        store = await PlanetStore.load(conn, planet_id, load_catalog())
        world, country = store.world, store.world.countries[cid]
        if max_price is not None and _price(world, country, command, args) > max_price:
            raise RuleError("STALE_PREVIEW", "The price has gone up. Please look at the new price first.")
        with friendly(world, country):
            result = world.submit(key, cid, command, now=_now(planet), **args)
        await store.save(conn)
        await conn.execute(
            "INSERT INTO country_commands VALUES ($1, $2, $3, $4, $5, $6, $7)",
            charter_id,
            key,
            user_id,
            command,
            json.dumps(wanted),
            json.dumps(result),
            world.minute,
        )
    remember(store)
    return result


def _price(w, c, command: str, args: dict) -> int:
    if command == "found_town":
        return towns.quote(w, c)["cost"]
    if command == "purchase":
        q = market.reserve_quote(w, args["res"], args["qty"])
        return q["value"] + q["fee"] + q["freight"]
    return construction.quote(w, c, args["type"], args.get("level", -1))["cost"]


class friendly:
    """Turns a refusal of the rules into words for the player."""

    def __init__(self, w, c):
        self.w, self.c = w, c

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        if kind is not RuleError:
            return
        text = error.detail or error.code
        if error.code == "INSUFFICIENT_FUNDS":
            who = "treasury does" if ":gov" in text else "companies do"
            text = f"the {who} not have enough money"
        elif error.code == "INSUFFICIENT_STOCK" and text in self.w.catalog.resources:
            text = f"there is not enough {name(text)} in storage"
        text = text[:1].upper() + text[1:]
        raise RuleError(error.code, text if text.endswith(".") else text + ".") from None


def name(id: str) -> str:
    return id.replace("_", " ")


def attempt(w, c, command: str, **args) -> dict | None:
    """Try a command on a throwaway planet. Returns the problem, or None if it would be accepted."""
    try:
        with friendly(w, c):
            w.submit("preview", c.id, command, **args)
    except RuleError as error:
        return {"code": error.code, "message": error.detail}
    return None


# --- previews


async def preview_project(
    conn, user_id: UUID, charter_id: UUID, bid: str, level: int = -1, plot: int | None = None
) -> dict:
    w, c, _ = await open_country(conn, user_id, charter_id)
    return project_preview(w, c, bid, level, plot)


def project_preview(w, c, bid: str, level: int, plot: int | None = None) -> dict:
    b, r = w.catalog.building(bid), w.rules
    if level not in (-1, 0, 1):
        raise RuleError("RULE_FORBIDDEN", "Level 3 is the highest level.")
    q = construction.quote(w, c, bid, level)
    firm, payer = c.acct("firm"), c.acct(q["payer"])
    materials = [
        {"resource": k, "need_lots": v / LOT, "have_lots": w.goods.have(firm, k) / LOT}
        for k, v in q["materials"].items()
    ]
    cash, plots = w.ledger[payer], economy.plots_used(w, c)
    command, extra = ("build", {}) if level < 0 else ("upgrade", {"level": level})
    problem = attempt(w, c, command, type=bid, plot=plot, **extra)
    # What the finished work changes per day, at full staff.
    tables = (r.level_output, r.level_workers, r.level_upkeep)
    old = (0, 0, 0) if level < 0 else tuple(t[level] for t in tables)
    new = tuple(t[level + 1] for t in tables)
    quality = c.quality.get(bid, 1000)
    posts = -(-b.workers * new[1] // 100) + (-b.workers * old[1] // 100)
    more = new[0] - old[0]
    return {
        "type": bid,
        "from_level": level,
        "plot": plot,
        "price_minor": q["cost"],
        "payer": OWNER[q["payer"]],
        "payer_has_minor": cash,
        "materials": materials,
        "hours": q["minutes"] // HOUR,
        "ready_in_hours": None if problem else finish_hours(w, c)[-1],
        "crew": r.crew,
        "stage_needed": q["stage"],
        "plots": {"used": plots, "total": r.plots},
        "per_day": {
            "inputs_lots": {k: v * more * quality / 100_000 / LOT for k, v in b.inputs.items()},
            "outputs_lots": {k: v * more * quality / 100_000 / LOT for k, v in b.outputs.items()},
            "deposits_lots": {k: v * more * quality / 100_000 / LOT for k, v in b.deposits.items()},
            "capacity": {k: v * more * quality // 100_000 for k, v in b.capacity.items()},
            "wages_minor": posts * r.wage,
            "upkeep_minor": b.upkeep * (new[2] - old[2]) // 100,
        },
        "workers": posts,
        "quality_percent": quality / 10,
        "problem": problem,
    }


async def preview_town(conn, user_id: UUID, charter_id: UUID, x: int, y: int) -> dict:
    w, c, _ = await open_country(conn, user_id, charter_id)
    land = await land_of(conn, charter_id)
    q, firm = towns.quote(w, c), c.acct("firm")
    cash = w.ledger[c.acct("gov")]
    try:
        with friendly(w, c):
            layout.check_ground(land["border"], (x, y), land["signs"])
        problem = attempt(w, c, "found_town", x=x, y=y, center=list(land["center"]))
    except RuleError as error:
        problem = {"code": error.code, "message": error.detail}
    return {
        "x": x,
        "y": y,
        "price_minor": q["cost"],
        "payer": OWNER[q["payer"]],
        "payer_has_minor": cash,
        "materials": [
            {"resource": k, "need_lots": v / LOT, "have_lots": w.goods.have(firm, k) / LOT}
            for k, v in q["materials"].items()
        ],
        "hours": q["minutes"] // HOUR,
        "ready_in_hours": None if problem else finish_hours(w, c)[-1],
        "problem": problem,
    }


async def found_town(conn, user_id: UUID, charter_id: UUID, key: str, x: int, y: int, max_price: int) -> int:
    await own_country(conn, user_id, charter_id)
    land = await land_of(conn, charter_id)
    with friendly(None, None):
        layout.check_ground(land["border"], (x, y), land["signs"])
    args = {"x": x, "y": y, "center": list(land["center"])}
    return await execute(conn, user_id, charter_id, key, "found_town", args, max_price)


def finish_hours(w, c) -> list[int | None]:
    """Hours until each project is done if the number of free workers stays as it is now."""
    crews = diagnosis.next_hour(w, c)["crews"]
    left = [(p.minutes - p.done) // HOUR for p in c.projects]
    done: list[int | None] = [None] * len(left)
    hour, waiting = 0, list(range(len(left)))
    while crews and waiting:
        hour += 1
        for n in waiting[:crews]:
            left[n] -= 1
            if left[n] <= 0:
                done[n] = hour
        waiting = [n for n in waiting if left[n] > 0]
    return done


async def preview_purchase(
    conn, user_id: UUID, charter_id: UUID, res: str, qty: int, actor: str, credit: bool
) -> dict:
    w, c, now = await open_country(conn, user_id, charter_id)
    q, have = market.reserve_quote(w, res, qty), w.ledger[c.acct(actor)]
    share = market.reserve_share(w, c, res)
    problem = attempt(w, c, "purchase", now=now, res=res, qty=qty, actor=actor, credit=credit)
    return {
        "resource": res,
        "lots": qty / LOT,
        "price_minor_per_lot": q["price"],
        "goods_minor": q["value"],
        "fee_minor": q["fee"],
        "freight_minor": q["freight"],
        "total_minor": q["value"] + q["fee"] + q["freight"],
        "arrives_in_minutes": q["minutes"],
        "payer": OWNER[actor],
        "payer_has_minor": have,
        "credit": credit,
        "share_left_lots": share / LOT,
        "problem": problem,
    }


async def preview_tax(conn, user_id: UUID, charter_id: UUID, rate: int) -> dict:
    """Doc 06 asks for the cost of a policy: here, what moves between households and the treasury."""
    w, c, _ = await open_country(conn, user_id, charter_id)
    if not 0 <= rate <= w.rules.income_tax_max:
        raise RuleError("OVER_CAP", f"Income tax can be at most {w.rules.income_tax_max / 10_000:g}%.")
    hour = diagnosis.next_hour(w, c)
    gross = sum(hour["wages"].values()) * 24 + sum(economy.upkeep_per_day(w, c, o) for o in ("firm", "gov"))
    return {
        "percent": rate * 100 / PPM,
        "now_percent": c.income_tax * 100 / PPM,
        "pay_per_day_minor": gross,
        "tax_now_minor": gross * c.income_tax // PPM,
        "tax_then_minor": gross * rate // PPM,
    }
