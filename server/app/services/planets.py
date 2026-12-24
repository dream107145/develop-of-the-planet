"""Creates planets with their maps, and reads what everyone may see about them."""

import json
from functools import lru_cache

from app.content import load_catalog
from app.domain import agents
from app.domain.agents import STRATEGIES
from app.domain.errors import RuleError
from app.domain.geography import EXTRACTORS, SCALE, Site, generate_map
from app.domain.market import ring_distance
from app.domain.rules import C, Rules
from app.repositories.planet_store import PlanetStore
from app.repositories.planets import country_id

TRADERS = 8  # decision T1: with fewer active countries there is nobody to trade with
FREE_SHARE = 6  # computers never take more than one country in six, so 40 of 48 stay free
PLANS = [
    ("care", "industry"),
    ("metals", "industry"),
    ("agri", "food"),
    ("builder", "trade"),
    ("balanced", "food"),
]
GREYS = ["#8a94a3", "#6f7d8c", "#a3a08a", "#7d8a7f"]


def _wkt(site: Site) -> tuple[str, str]:
    ring = ", ".join(f"{x} {y}" for x, y in site.border)
    return f"POLYGON(({ring}))", f"POINT({site.center[0]} {site.center[1]})"


async def create_planet(
    conn,
    name: str,
    seed: int,
    slots: int = 48,
    rules: Rules | None = None,
    computers: int | None = None,
    speed: int = 1,
):
    """Create the economy and the map together. Returns the planet's id.

    `computers` fixes how many countries the computer runs, at most half of them. Without it there are only as
    many as trade needs.
    """
    if computers is not None and not 0 <= computers <= slots // 2:
        raise RuleError("INVALID", "At least half of the countries must stay free for people.")
    rules, catalog = rules or Rules(), load_catalog()
    kinds = sorted({d for b in catalog.buildings.values() for d in b.deposits})
    world_map = generate_map(seed, slots, kinds, rules.deposit_types)
    async with conn.transaction():
        store = await PlanetStore.create(conn, rules, catalog, slots, seed)
        await conn.execute(
            "UPDATE planets SET name = $2, computers = $3, speed = $4 WHERE id = $1",
            store.id,
            name,
            computers,
            speed,
        )
        await conn.execute(
            "INSERT INTO planet_maps VALUES ($1, $2, $3, $4, $5, $6, $7)",
            store.id,
            world_map.width,
            world_map.height,
            world_map.columns,
            world_map.rows,
            world_map.terrain,
            world_map.elevation,
        )
        await conn.executemany(
            """INSERT INTO charters (planet_id, slot, land_name, profile, position, quality, deposits,
                                     deposit_places, neighbors, coastal, border, center)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::text::geometry, $12::text::geometry)""",
            [
                (
                    store.id,
                    s.slot,
                    s.name,
                    s.profile,
                    s.position,
                    json.dumps(s.quality),
                    s.deposits,
                    json.dumps(s.deposit_places),
                    s.neighbors,
                    s.coastal,
                    *_wkt(s),
                )
                for s in world_map.sites
            ],
        )
        if await conn.fetchval(OVERLAPS, store.id):
            raise RuleError("CONFLICT", "generated countries overlap")
    return store.id


async def update_rules(conn, rules: Rules | None = None) -> list[tuple[str, str, str]]:
    """Move planets made with older rules to the current ones. Balances and goods stay as they are."""
    rules, moved = rules or Rules(), []
    async with conn.transaction():
        await PlanetStore.keep_rules(conn, rules)
        rows = await conn.fetch(
            """SELECT p.id, p.name, r.version FROM planets p JOIN rule_sets r ON r.hash = p.rules_hash
               WHERE p.rules_hash <> $1 ORDER BY p.started_at FOR UPDATE OF p""",
            rules.hash,
        )
        for row in rows:
            await conn.execute(
                "UPDATE planets SET rules_hash = $2, version = version + 1 WHERE id = $1",
                row["id"],
                rules.hash,
            )
            store = await PlanetStore.load(conn, row["id"], load_catalog())  # refuses anything inconsistent
            await store.save(conn)
            moved.append((row["name"], row["version"], rules.version))
    return moved


async def want_computers(conn, name: str, total: int) -> None:
    """Set how many countries of a planet the computer runs. `add_computers` then adds the missing ones."""
    async with conn.transaction():
        rows = await conn.fetch(
            """SELECT p.id, p.slots,
                      (SELECT count(*) FROM charters c WHERE c.planet_id = p.id AND c.computer) AS now
               FROM planets p WHERE p.name = $1 AND p.practice_user IS NULL FOR UPDATE""",
            name,
        )
        if len(rows) != 1:
            raise RuleError("NOT_FOUND", f"There are {len(rows)} planets with this name.")
        planet = rows[0]
        if total > planet["slots"] // 2:
            raise RuleError("INVALID", "At least half of the countries must stay free for people.")
        if total < planet["now"]:
            raise RuleError("INVALID", f"The computer already runs {planet['now']} countries here.")
        await conn.execute("UPDATE planets SET computers = $2 WHERE id = $1", planet["id"], total)


async def add_computers(conn, planet_id) -> int:
    """Give a planet its computer-run countries, spread over the trade hubs. Returns how many are new.

    That is the planet's own number, or as many as it takes to have TRADERS active countries.
    """
    async with conn.transaction():
        wanted = await conn.fetchval("SELECT computers FROM planets WHERE id = $1 FOR UPDATE", planet_id)
        lands = await conn.fetch("SELECT * FROM charters WHERE planet_id = $1 ORDER BY slot", planet_id)
        taken = [r for r in lands if r["country_name"]]
        first = sum(r["computer"] for r in taken)
        if wanted is None:
            missing = min(TRADERS, len(lands) // FREE_SHARE) - len(taken)
        else:
            missing = min(wanted - first, len(lands) - len(taken))
        if missing <= 0:
            return 0
        store = await PlanetStore.load(conn, planet_id, load_catalog())
        names = {r["country_name"].lower() for r in taken}
        for n in range(first, first + missing):
            strategy, focus = PLANS[n % len(PLANS)]
            needs = {d for b in STRATEGIES[strategy] for d in store.world.catalog.buildings[b].deposits}
            land = max(
                (r for r in lands if r not in taken),
                key=lambda r: (
                    needs <= set(r["deposits"]),
                    min((ring_distance(r["position"], t["position"]) for t in taken), default=0),
                    -r["slot"],
                ),
            )
            taken.append(land)
            name = land["land_name"] if land["land_name"].lower() not in names else "New " + land["land_name"]
            await conn.execute(
                """UPDATE charters SET computer = true, country_name = $2, capital_name = $3, flag = $4,
                                       focus = $5, claim_key = 'computer', claimed_at = now()
                   WHERE id = $1""",
                land["id"],
                name,
                f"{name} City",
                json.dumps(
                    {
                        "pattern": "plain",
                        "colors": [GREYS[n % len(GREYS)], "#ffffff", "#ffffff"],
                        "emblem": "none",
                    }
                ),
                focus,
            )
            slot = land["slot"]
            c = store.world.activate(
                slot, country_id(slot), json.loads(land["quality"]), land["position"], tuple(land["deposits"])
            )
            agents.appoint(store.world, c, strategy)
        await store.save(conn)
    return missing


OVERLAPS = """SELECT count(*) FROM charters a JOIN charters b
              ON a.planet_id = b.planet_id AND a.slot < b.slot AND a.border && b.border
              WHERE a.planet_id = $1 AND ST_Relate(a.border, b.border, 'T********')"""


async def list_planets(conn) -> list[dict]:
    rows = await conn.fetch(
        """SELECT p.id, p.name, p.slots, p.started_at, p.speed, p.minute, r.version AS rules_version,
                  count(c.owner_id) AS claimed, count(*) FILTER (WHERE c.computer) AS computer
           FROM planets p JOIN rule_sets r ON r.hash = p.rules_hash JOIN charters c ON c.planet_id = p.id
           WHERE p.practice_user IS NULL GROUP BY p.id, r.version ORDER BY p.started_at"""
    )
    return [dict(r) | {"free": r["slots"] - r["claimed"] - r["computer"]} for r in rows]


async def planet_map(conn, planet_id) -> dict:
    """The part of a planet that never changes."""
    row = await conn.fetchrow("SELECT * FROM planet_maps WHERE planet_id = $1", planet_id)
    if row is None:
        raise RuleError("NOT_FOUND", "There is no such planet.")
    regions = await conn.fetch(
        """SELECT slot, neighbors, deposit_places, ST_AsGeoJSON(border, 0) AS border,
                  ST_X(center)::int AS x, ST_Y(center)::int AS y
           FROM charters WHERE planet_id = $1 ORDER BY slot""",
        planet_id,
    )
    return {
        **{k: row[k] for k in ("planet_id", "columns", "rows", "terrain", "elevation")},
        "width": row["width"] * SCALE,
        "height": row["height"] * SCALE,
        "regions": [
            {
                "slot": r["slot"],
                "neighbors": r["neighbors"],
                "center": [r["x"] * SCALE, r["y"] * SCALE],
                "deposit_places": {
                    k: [v * SCALE for v in place] for k, place in json.loads(r["deposit_places"]).items()
                },
                "border": [v * SCALE for point in json.loads(r["border"])["coordinates"][0] for v in point],
            }
            for r in regions
        ],
    }


@lru_cache
def starting_package(config: str) -> dict:
    """What every new country receives, from the planet's own rules."""
    rules = json.loads(config)
    return {
        "population": rules["population"],
        "money_minor": rules["endowment"],
        "money_total_c": sum(rules["endowment"].values()) // C,
        "goods_millilots": rules["starter_goods"],
        "buildings": rules["starter_buildings"],
        "plots": rules["plots"],
    }


async def charters(conn, planet_id) -> dict:
    """Every country slot, comparable before a claim, and who holds it. Nothing private is included."""
    planet = await conn.fetchrow(
        """SELECT p.*, r.config::text AS config FROM planets p JOIN rule_sets r ON r.hash = p.rules_hash
           WHERE p.id = $1""",
        planet_id,
    )
    if planet is None:
        raise RuleError("NOT_FOUND", "There is no such planet.")
    rows = await conn.fetch(
        """SELECT c.*, u.name AS owner FROM charters c LEFT JOIN users u ON u.id = c.owner_id
           WHERE c.planet_id = $1 ORDER BY c.slot""",
        planet_id,
    )
    places = [r["position"] for r in rows]
    out = []
    for r in rows:
        hubs = [ring_distance(r["position"], p) for r2, p in zip(rows, places, strict=True) if r2 is not r]
        quality = json.loads(r["quality"])
        out.append(
            {
                "id": r["id"],
                "slot": r["slot"],
                "land_name": r["land_name"],
                "profile": r["profile"],
                "coastal": r["coastal"],
                "deposits": r["deposits"],
                "quality_percent": {k: v / 10 for k, v in quality.items() if _useful(k, r["deposits"])},
                "neighbors": r["neighbors"],
                "average_trade_hubs": round(sum(hubs) / max(1, len(hubs)), 1),
                "claimed": r["country_name"] is not None,
                "country": None
                if r["country_name"] is None
                else {
                    "name": r["country_name"],
                    "capital": r["capital_name"],
                    "flag": json.loads(r["flag"]),
                    "computer": r["computer"],
                    "player": r["owner"],
                    "claimed_at": r["claimed_at"],
                },
            }
        )
    return {
        "planet_id": planet_id,
        "version": planet["version"],
        "starting_package": starting_package(planet["config"]),
        "charters": out,
    }


def _useful(building: str, deposits: list[str]) -> bool:
    """Leave out the quality of mines and mills that this land cannot have."""
    needs = load_catalog().buildings[building].deposits
    return building not in EXTRACTORS or all(d in deposits for d in needs)
