"""Live updates over a WebSocket.

The client sends {"token": "...", "planet": "...", "country": "..."} first; the player's own country may be
left out. The server answers with the planet's current version and sends a new message after every committed
change that concerns this player. Messages carry no data, only what they are about: "all" (an hour has passed,
or a country is new), "own" (the player's country) or "market" (orders of others). The client then reads what
it shows again, so a lost message or a reconnect can never leave it with wrong numbers.
"""

import asyncio
import json
import logging
import random
from collections import Counter
from uuid import UUID

import asyncpg
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.auth import check_may_play
from app.domain.errors import RuleError
from app.services import accounts
from app.services.commands import own_country

log = logging.getLogger("app.events")
router = APIRouter()
CHANNEL = "planet_changes"
MOST_OPEN = 5  # connections of one player at the same time


SPREAD = 0.03  # seconds for each listener: they must not all read the new hour in the same moment


class Listener:
    def __init__(self, country: str | None):
        self.country, self.about, self.event = country, {"all"}, asyncio.Event()
        self.event.set()

    def tell(self, news: dict) -> None:
        if news.get("everyone") or self.country is None:
            self.about.add("all")
        elif self.country in news["countries"]:
            self.about.add("own")
        if news.get("market"):
            self.about.add("market")
        if self.about:
            self.event.set()


class Hub:
    """One database connection listens for changes and passes them to every open socket."""

    def __init__(self, url: str):
        self.url = url
        self.open: Counter = Counter()  # connections of each player
        self.waiting: dict[str, set[Listener]] = {}

    def _wake(self, news: dict | None = None) -> None:
        groups = self.waiting.values() if news is None else [self.waiting.get(news["planet"], ())]
        for group in groups:
            for listener in group:
                listener.tell(news or {"everyone": True})

    async def _listen(self) -> None:
        conn, closed = await asyncpg.connect(self.url, timeout=5), asyncio.Event()
        try:
            conn.add_termination_listener(lambda _: closed.set())
            await conn.add_listener(CHANNEL, lambda _c, _p, _ch, text: self._wake(json.loads(text)))
            self._wake()  # something may have changed while nobody was listening
            await closed.wait()
        finally:
            conn.terminate()

    async def run(self) -> None:
        while True:
            try:
                await self._listen()
            except Exception as exc:  # a lost connection can raise almost anything; always listen again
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
        user = await accounts.user_of(pool, str(hello["token"]))
        check_may_play(user, socket.app.state.settings)
        planet, country = UUID(str(hello["planet"])), None
        await _current(pool, planet)
        if hello.get("country"):
            _, country = await own_country(pool, user.id, UUID(str(hello["country"])))
    except (RuleError, KeyError, ValueError, TypeError, TimeoutError):
        await socket.close(4401)
        return
    except WebSocketDisconnect:
        return
    if hub.open[user.id] >= MOST_OPEN:
        await socket.close(4429)
        return
    hub.open[user.id] += 1
    listener = Listener(country)
    group = hub.waiting.setdefault(str(planet), set())
    group.add(listener)

    async def send() -> None:
        first = True
        while True:
            await listener.event.wait()
            if "all" in listener.about and not first:
                await asyncio.sleep(random.random() * min(1, SPREAD * (len(group) - 1)))
            first = False
            about = sorted(listener.about)  # several quick changes become one message
            listener.about.clear()
            listener.event.clear()
            await socket.send_json(await _current(pool, planet) | {"about": about})

    async def wait_for_close() -> None:
        while True:
            await socket.receive_text()  # nothing more is expected; this notices the disconnect

    tasks = [asyncio.create_task(send()), asyncio.create_task(wait_for_close())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        group.discard(listener)
        hub.open[user.id] -= 1
        for task in tasks:
            task.cancel()
        await asyncio.wait(tasks)
        for task in tasks:
            error = None if task.cancelled() else task.exception()
            if error and not isinstance(error, WebSocketDisconnect):
                log.warning("live updates stopped: %r", error)  # the client reconnects
