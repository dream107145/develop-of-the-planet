"""Creates planets with their maps, and reads what everyone may see about them."""

import json
from functools import lru_cache

from app.content import load_catalog
from app.domain.errors import RuleError
from app.domain.geography import EXTRACTORS, Site, generate_map
from app.domain.market import ring_distance
from app.domain.rules import C, Rules
from app.repositories.planet_store import PlanetStore


def country_id(slot: int) -> str:
    """The name of a slot's country inside the simulation. It never changes, unlike the display name."""
    return f"c{slot:03d}"


def _wkt(site: Site) -> tuple[str, str]:
    ring = ", ".join(f"{x} {y}" for x, y in site.border)
    return f"POLYGON(({ring}))", f"POINT({site.center[0]} {site.center[1]})"


async def create_planet(conn, name: str, seed: int, slots: int = 48, rules: Rules | None = None):
    """Create the economy and the map together. Returns the planet's id."""
    rules, catalog = rules or Rules(), load_catalog()
    kinds = sorted({d for b in catalog.buildings.values() for d in b.deposits})
    world_map = generate_map(seed, slots, kinds, rules.deposit_types)
    async with conn.transaction():
        store = await PlanetStore.create(conn, rules, catalog, slots, seed)
        await conn.execute("UPDATE planets SET name = $2 WHERE id = $1", store.id, name)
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


OVERLAPS = """SELECT count(*) FROM charters a JOIN charters b
              ON a.planet_id = b.planet_id AND a.slot < b.slot AND a.border && b.border
              WHERE a.planet_id = $1 AND ST_Relate(a.border, b.border, 'T********')"""


async def list_planets(conn) -> list[dict]:
    rows = await conn.fetch(
        """SELECT p.id, p.name, p.slots, p.started_at, p.minute, r.version AS rules_version,
                  count(c.owner_id) AS claimed
           FROM planets p JOIN rule_sets r ON r.hash = p.rules_hash JOIN charters c ON c.planet_id = p.id
           GROUP BY p.id, r.version ORDER BY p.started_at"""
    )
    return [dict(r) | {"free": r["slots"] - r["claimed"]} for r in rows]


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
        **{k: row[k] for k in ("planet_id", "width", "height", "columns", "rows", "terrain", "elevation")},
        "regions": [
            {
                "slot": r["slot"],
                "neighbors": r["neighbors"],
                "center": [r["x"], r["y"]],
                "deposit_places": json.loads(r["deposit_places"]),
                "border": [v for point in json.loads(r["border"])["coordinates"][0] for v in point],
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
                "claimed": r["owner_id"] is not None,
                "country": None
                if r["owner_id"] is None
                else {
                    "name": r["country_name"],
                    "capital": r["capital_name"],
                    "flag": json.loads(r["flag"]),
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
