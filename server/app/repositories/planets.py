"""Quick reading of a planet that many players look at."""

import asyncio
from uuid import UUID

from app.content import load_catalog
from app.repositories.planet_store import PlanetStore


def country_id(slot: int) -> str:
    """The name of a slot's country inside the simulation. It never changes, unlike the display name."""
    return f"c{slot:03d}"


_loaded: dict[UUID, tuple[int, object]] = {}
_loading: dict[UUID, asyncio.Lock] = {}


def remember(store: PlanetStore) -> None:
    """After a commit: the planet is already in memory, so the next reader need not load it."""
    _loaded[store.id] = store.version, store.world


def forget(planet_id: UUID) -> None:
    _loaded.pop(planet_id, None)
    _loading.pop(planet_id, None)


async def latest(conn, planet_id: UUID):
    """The saved planet, loaded once per version however many players look at it. Never change it."""
    async with _loading.setdefault(planet_id, asyncio.Lock()):
        version = await conn.fetchval("SELECT version FROM planets WHERE id = $1", planet_id)
        if planet_id not in _loaded or _loaded[planet_id][0] != version:
            store = await PlanetStore.load(conn, planet_id, load_catalog())
            _loaded[planet_id] = store.version, store.world
        return _loaded[planet_id][1]
