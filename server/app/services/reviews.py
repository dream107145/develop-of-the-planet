"""Unusual trade between players, for the person who runs the planet (decision U5 of Stage 4)."""

from uuid import UUID

from app.content import load_catalog
from app.domain import review
from app.domain.errors import RuleError
from app.domain.rules import DAY, LOT, C
from app.repositories.planet_store import PlanetStore


async def listing(conn, everything: bool = False) -> list[str]:
    """Each case with the deals behind it, in words."""
    out = []
    cases = await conn.fetch(
        """SELECT r.*, p.name AS planet FROM reviews r JOIN planets p ON p.id = r.planet_id
           WHERE r.status = 'open' OR $1 ORDER BY p.started_at, r.id""",
        everything,
    )
    for x in cases:
        who = {
            r["cid"]: f"{r['country_name']} ({r['player']})"
            for r in await conn.fetch(
                """SELECT 'c' || lpad(c.slot::text, 3, '0') AS cid, c.country_name, u.name AS player
                   FROM charters c JOIN users u ON u.id = c.owner_id WHERE c.planet_id = $1""",
                x["planet_id"],
            )
        }
        out.append(
            f"{x['planet_id']}/{x['id']}  {x['planet']}, day {x['minute'] // DAY}: {who[x['a']]} and "
            f"{who[x['b']]}: {review.KINDS[x['kind']]}, {x['value'] // C:,} C. Status: {x['status']}"
        )
        deals = await conn.fetch(
            """SELECT * FROM deals WHERE planet_id = $1 AND minute BETWEEN $2 AND $3
               AND seller IN ($4, $5) AND buyer IN ($4, $5) ORDER BY seq""",
            x["planet_id"],
            x["minute"] - 7 * DAY,
            x["minute"],
            x["a"],
            x["b"],
        )
        for d in deals:
            how = "contract" if d["contract"] else "market"
            out.append(
                f"    day {d['minute'] // DAY + 1}: {who[d['seller']]} sold {d['qty'] / LOT:,.4g} lots of "
                f"{d['res'].replace('_', ' ')} at {d['price'] / C:,.0f} C ({how})"
            )
    return out


async def decide(conn, case: str, fine: bool) -> None:
    planet, _, number = case.partition("/")
    planet_id = UUID(planet)
    async with conn.transaction():
        await conn.execute("SELECT FROM planets WHERE id = $1 FOR UPDATE", planet_id)
        store = await PlanetStore.load(conn, planet_id, load_catalog())
        if not any(str(x.id) == number for x in store.world.reviews):
            raise RuleError("NOT_FOUND", "There is no such case.")
        review.decide(store.world, int(number), fine)
        await store.save(conn)
