"""Runs every planet at its speed; at speed 1 a planet hour takes a real hour.

Run with: python -m app.workers.clock

After an outage it processes every missed hour, once and in order. Several copies may run at the same time:
the planet's row lock makes them take turns.
"""

import asyncio
import logging
from datetime import UTC, datetime

import asyncpg

from app.content import load_catalog
from app.domain.rules import HOUR
from app.repositories.planet_store import PlanetStore
from app.services import moderation
from app.services.planet_time import moment_of
from app.settings import load_settings

log = logging.getLogger("app.clock")
CHECK_EVERY = 1  # seconds
BATCH = 24  # hours per planet before the next planet gets its turn


KEEP_DAYS = 10  # days whose money records stay hourly; players see seven


async def sum_old_records(conn) -> int:
    """Sum up the money records of one old day for each planet. Returns how many records are gone."""
    days = await conn.fetch(
        """SELECT p.id, d.day FROM planets p CROSS JOIN LATERAL (
               SELECT coalesce(max(day) + 1, 0) AS day FROM ledger_days_summed WHERE planet_id = p.id) d
           WHERE p.practice_user IS NULL AND (d.day + 1 + $1) * 1440 <= p.minute""",
        KEEP_DAYS,
    )
    return sum([await conn.fetchval("SELECT sum_ledger_day($1, $2) + 1", *row) for row in days])


class Clock:
    def __init__(self):
        self.stores: dict = {}  # planets kept in memory between hours

    async def advance(self, conn, planet_id, now: datetime) -> bool:
        """Process one hour if a full hour has passed. Returns whether it did."""
        store = self.stores.pop(planet_id, None)  # put back only after a successful commit
        async with conn.transaction():
            planet = await conn.fetchrow(
                "SELECT version, minute, started_at, speed FROM planets WHERE id = $1 FOR UPDATE", planet_id
            )
            due = moment_of(planet, (planet["minute"] // HOUR + 1) * HOUR) <= now
            if due:
                if store is None or store.version != planet["version"]:  # for example after a claim
                    store = await PlanetStore.load(conn, planet_id, load_catalog())
                await moderation.keep_autopilots(conn, store)
                await store.advance_hour(conn)
        if store is not None:
            self.stores[planet_id] = store
        return due

    async def run_due(self, conn, now: datetime) -> int:
        """Give every planet up to BATCH hours. Returns how many hours were processed."""
        count = 0
        for row in await conn.fetch("SELECT id FROM planets WHERE practice_user IS NULL ORDER BY started_at"):
            try:
                for _ in range(BATCH):
                    if not await self.advance(conn, row["id"], now):
                        break
                    count += 1
            except (OSError, asyncpg.InterfaceError, asyncpg.PostgresConnectionError):
                raise
            except Exception:
                log.exception("planet %s could not advance; other planets continue", row["id"])
        return count


async def run(url: str) -> None:
    clock = Clock()
    while True:
        try:
            conn = await asyncpg.connect(url, timeout=10)
            try:
                log.info("connected")
                while True:
                    count = await clock.run_due(conn, datetime.now(UTC))
                    if count:
                        log.info("processed %d planet hours", count)
                    elif not await sum_old_records(conn):
                        await asyncio.sleep(CHECK_EVERY)
            finally:
                conn.terminate()  # a polite close can hang or fail on a broken connection
        except Exception as exc:  # whatever happened, the clock must go on; unsaved work was rolled back
            expected = isinstance(exc, (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError))
            log.warning("problem (%s); connecting again", type(exc).__name__, exc_info=not expected)
            clock.stores.clear()
            await asyncio.sleep(CHECK_EVERY)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    asyncio.run(run(load_settings().database_url))
