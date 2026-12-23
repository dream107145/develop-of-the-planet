"""Advances one planet hour by hour, saving each hour. Safe to kill and start again at any moment.

Run with: python -m app.workers.simulate PLANET_ID --until-hour 72
Running in real time comes in F5.
"""

import argparse
import asyncio

import asyncpg

from app.content import load_catalog
from app.domain.rules import HOUR
from app.repositories.planet_store import PlanetStore
from app.settings import load_settings


async def simulate(url: str, planet_id: str, until_hour: int) -> None:
    conn = await asyncpg.connect(url, timeout=10)
    try:
        store = await PlanetStore.load(conn, planet_id, load_catalog())
        while store.world.minute < until_hour * HOUR:
            await store.advance_hour(conn)
    finally:
        await conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("planet")
    parser.add_argument("--until-hour", type=int, required=True)
    args = parser.parse_args()
    asyncio.run(simulate(load_settings().database_url, args.planet, args.until_hour))
