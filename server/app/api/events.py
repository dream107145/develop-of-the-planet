"""Live updates over a WebSocket.

The client sends {"token": "...", "planet": "..."} first. The server answers with the planet's current version
and sends a new message after every committed change. Messages carry no data: the client then reads what it
shows again, so a lost message or a reconnect can never leave it with wrong numbers.
"""

import asyncio
import json
import logging
from uuid import UUID

import asyncpg
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.domain.errors import RuleError
from app.services import accounts

log = logging.getLogger("app.events")
router = APIRouter()
CHANNEL = "planet_changes"


class Hub:
    """One database connection listens for changes and passes them to every open socket."""

    def __init__(self, url: str):
        self.url = url
        self.waiting: dict[str, set[asyncio.Event]] = {}

    def _wake(self, planet: str | None = None) -> None:
        groups = self.waiting.values() if planet is None else [self.waiting.get(planet, ())]
        for group in groups:
            for event in group:
                event.set()

    async def _listen(self) -> None:
        conn, closed = await asyncpg.connect(self.url, timeout=5), asyncio.Event()
        try:
            conn.add_termination_listener(lambda _: closed.set())
            await conn.add_listener(CHANNEL, lambda _c, _p, _ch, planet: self._wake(planet))
            self._wake()  # something may have changed while nobody was listening
            await closed.wait()
        finally:
            await conn.close(timeout=5)

    async def run(self) -> None:
        while True:
            try:
                await self._listen()
            except (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
                log.warning("not listening for changes: %s", type(exc).__name__)
            await asyncio.sleep(2)


async def _current(pool, planet: UUID) -> dict:
    row = await pool.fetchrow("SELECT version, minute FROM planets WHERE id = $1", planet)
    if row is None:
        raise RuleError("NOT_FOUND", "planet")
    return {"type": "planet", "planet": str(planet), **row}


@router.websocket("/events")
async def events(socket: WebSocket) -> None:
    await socket.accept()
    pool, hub = socket.app.state.pool, socket.app.state.hub
    try:
        hello = json.loads(await asyncio.wait_for(socket.receive_text(), 10))
        await accounts.user_of(pool, str(hello["token"]))
        planet = UUID(str(hello["planet"]))
        await _current(pool, planet)
    except (RuleError, KeyError, ValueError, TypeError, TimeoutError):
        await socket.close(4401)
        return
    except WebSocketDisconnect:
        return
    changed = asyncio.Event()
    changed.set()
    group = hub.waiting.setdefault(str(planet), set())
    group.add(changed)

    async def send() -> None:
        while True:
            await changed.wait()
            changed.clear()  # several quick changes become one message
            await socket.send_json(await _current(pool, planet))

    async def wait_for_close() -> None:
        while True:
            await socket.receive_text()  # nothing more is expected; this notices the disconnect

    tasks = [asyncio.create_task(send()), asyncio.create_task(wait_for_close())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        group.discard(changed)
        for task in tasks:
            task.cancel()
        await asyncio.wait(tasks)
        for task in tasks:
            error = None if task.cancelled() else task.exception()
            if error and not isinstance(error, WebSocketDisconnect):
                log.warning("live updates stopped: %r", error)  # the client reconnects
