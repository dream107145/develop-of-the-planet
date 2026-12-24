"""Do the books still match? Judged from what the database holds, for the watcher and for restore drills."""

from app.content import load_catalog
from app.domain.errors import RuleError
from app.domain.rules import HOUR
from app.repositories.planet_store import PlanetStore

GOODS = """SELECT planet_id, resource FROM (
               SELECT planet_id, resource, available + reserved + in_transit AS qty FROM inventories
               UNION ALL
               SELECT planet_id, resource, CASE kind WHEN 'source' THEN -qty ELSE qty END FROM goods_flows
           ) all_goods GROUP BY planet_id, resource HAVING sum(qty) <> 0 ORDER BY 1, 2"""


async def wrong(conn) -> list[str]:
    """Everything that does not add up, in words. An empty list is what it must always be."""
    async with conn.transaction(isolation="repeatable_read", readonly=True):
        return [text async for text in _look(conn)]


async def _look(conn):
    names = {r["id"]: r["name"] for r in await conn.fetch("SELECT id, name FROM planets")}
    for r in await conn.fetch("SELECT * FROM account_mismatches ORDER BY planet_id, name LIMIT 20"):
        gap = r["balance"] - r["posted"]
        yield f"{names[r['planet_id']]}: account {r['name']} differs from its history by {gap} minor units"
    for r in await conn.fetch(
        "SELECT planet_id, sum(balance) AS total FROM accounts GROUP BY planet_id HAVING sum(balance) <> 0"
    ):
        yield f"{names[r['planet_id']]}: {r['total']} minor units too much money"
    for r in await conn.fetch(
        """SELECT DISTINCT p.planet_id, t.memo FROM ledger_postings p
           JOIN ledger_transactions t ON (t.planet_id, t.id) = (p.planet_id, p.transaction_id)
           WHERE p.account = 'genesis' AND t.memo <> 'genesis'"""
    ):
        yield f"{names[r['planet_id']]}: new money was created by '{r['memo']}'"
    for r in await conn.fetch(GOODS):
        yield f"{names[r['planet_id']]}: the amount of {r['resource']} does not match what was made and used"
    for r in await conn.fetch(
        """SELECT p.id, p.minute, count(h.minute) AS hours, coalesce(max(h.minute), 0) AS last
           FROM planets p LEFT JOIN planet_hours h ON h.planet_id = p.id
           WHERE p.practice_user IS NULL GROUP BY p.id"""
    ):
        if r["hours"] * HOUR != r["minute"] or r["last"] != r["minute"]:
            yield f"{names[r['id']]}: {r['hours']} hours are recorded at minute {r['minute']}"
    for r in await conn.fetch("SELECT id FROM planets WHERE practice_user IS NULL"):
        try:  # loading also checks deposits, goods on their way and building sites
            await PlanetStore.load(conn, r["id"], load_catalog())
        except RuleError as error:
            yield f"{names[r['id']]}: {error.code} {error.detail or ''}".strip()
