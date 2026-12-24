"""48 active countries, and 24 people who play at the same time (exit gate of Stage 5).

It needs a quiet computer, so it only runs when asked:
LOAD_TEST=1 python -m pytest -s server/tests/test_load.py
"""

import asyncio
import json
import os
import random
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import asyncpg
import httpx
import pytest
import websockets
from app.content import load_catalog
from app.domain import agents
from app.repositories.planet_store import PlanetStore
from app.services import planets
from app.services.planet_time import set_speed

SERVER = Path(__file__).parents[1]
DAYS, SECONDS, PLAYERS = 7, 45, 24
THINK = float(os.environ.get("THINK", 10))  # seconds between the decisions of one player
FLAG = {"pattern": "plain", "colors": ["#112233", "#ffffff", "#ffffff"], "emblem": "none"}


def show(name: str, seconds: list[float]) -> float:
    """Print a line and return the time that 95% stay below."""
    seconds = sorted(seconds)
    high = seconds[int(len(seconds) * 0.95)]
    middle = seconds[len(seconds) // 2]
    print(f"{name:22} {len(seconds):5}  median {middle * 1000:5.0f} ms  95% {high * 1000:5.0f} ms")
    return high


async def prepare(url: str, world: uuid.UUID) -> list[str]:
    """A week of play by scripts, saved every hour. Then the players take over their countries."""
    conn = await asyncpg.connect(url)
    await conn.execute("ALTER SYSTEM SET fsync = on")  # as a real server
    await conn.execute("SELECT pg_reload_conf()")
    await planets.add_computers(conn, world)
    store = await PlanetStore.load(conn, world, load_catalog())
    mine = [c for c in store.world.countries.values() if not c.computer]
    for n, c in enumerate(mine):
        agents.appoint(store.world, c, list(agents.STRATEGIES)[n % len(agents.STRATEGIES)])
    for _ in range(DAYS * 24):
        await store.advance_hour(conn)
    for c in mine:
        c.computer = {}
    await store.save(conn)
    await set_speed(conn, 240)  # an hour every 15 seconds
    rows = await conn.fetch("SELECT id FROM charters WHERE owner_id IS NOT NULL ORDER BY slot")
    await conn.close()
    return [str(r["id"]) for r in rows]


class Crowd:
    def __init__(self, base: str, url: str, world: str):
        self.base, self.url, self.world = base, url, world
        self.times: dict[str, list[float]] = {}
        self.delays: list[float] = []
        self.saved: dict[int, float] = {}
        self.problems: list = []
        self.end = time.time() + SECONDS

    async def ask(self, http, name, method, path, headers, body=None):
        headers = headers | ({"Idempotency-Key": uuid.uuid4().hex} if method == "PUT" else {})
        start = time.perf_counter()
        try:
            code = (await http.request(method, self.base + path, headers=headers, json=body)).status_code
        except httpx.HTTPError as exc:
            code = type(exc).__name__
        self.times.setdefault(name, []).append(time.perf_counter() - start)
        if code not in (200, 201):
            self.problems.append((name, code))

    async def watch(self, http, headers, land):
        """What the client reads after each message, as in overview.gd."""
        hello = {"token": headers["Authorization"].split()[1], "planet": self.world, "country": land}
        async with websockets.connect(self.base.replace("http", "ws") + "events") as ws:
            await ws.send(json.dumps(hello))
            while time.time() < self.end:
                try:
                    message = json.loads(await asyncio.wait_for(ws.recv(), 2))
                except TimeoutError:
                    continue
                if message["version"] in self.saved:
                    self.delays.append(time.time() - self.saved[message["version"]])
                if {"all", "own"} & set(message["about"]):
                    await self.ask(http, "dashboard", "GET", f"countries/{land}/dashboard", headers)
                    await self.ask(http, "management", "GET", f"countries/{land}/management", headers)
                if "all" in message["about"]:
                    await self.ask(http, "charters", "GET", f"planets/{self.world}/charters", headers)

    async def play(self, http, headers, land, dice):
        await asyncio.sleep(dice.random() * THINK)
        while time.time() < self.end:
            match dice.randrange(4):
                case 0:
                    path = f"countries/{land}/policies/income_tax/preview"
                    await self.ask(http, "preview", "POST", path, headers, {"percent": 12})
                case 1:
                    await self.ask(http, "trade", "GET", f"countries/{land}/trade", headers)
                case 2:
                    await self.ask(http, "rankings", "GET", f"planets/{self.world}/rankings", headers)
            share = {"percent": dice.choice([80, 90, 100])}
            await self.ask(http, "decision", "PUT", f"countries/{land}/staffing/farm", headers, share)
            await asyncio.sleep(THINK * (0.5 + dice.random()))

    async def note_saves(self):
        conn, last = await asyncpg.connect(self.url), 0
        while time.time() < self.end:
            version = await conn.fetchval("SELECT version FROM planets WHERE id = $1", uuid.UUID(self.world))
            if version != last:
                self.saved[version] = time.time()
                last = version
            await asyncio.sleep(0.01)
        await conn.close()

    async def run(self, players, lands):
        limits = httpx.Limits(max_connections=200, max_keepalive_connections=0)
        async with httpx.AsyncClient(timeout=30, limits=limits) as http:
            both = list(zip(players, lands, strict=True))
            await asyncio.gather(
                self.note_saves(),
                *(self.watch(http, h, land) for h, land in both),
                *(self.play(http, h, land, random.Random(n)) for n, (h, land) in enumerate(both)),
            )


@pytest.mark.skipif(not os.environ.get("LOAD_TEST"), reason="set LOAD_TEST=1 on a quiet computer")
def test_24_players_at_once(api, make_planet, make_players, monkeypatch, tmp_path):
    world, players = make_planet(slots=48), make_players(PLAYERS)
    for n, headers in enumerate(players):
        body = {"country_name": f"Land {n}", "capital_name": f"Town {n}", "flag": FLAG, "focus": "food"}
        headers = headers | {"Idempotency-Key": f"claim-{n:04}"}
        assert (
            api.post(f"planets/{world}/charters/{n * 2}/claim", headers=headers, json=body).status_code == 201
        )
    monkeypatch.setattr(planets, "TRADERS", 48)
    monkeypatch.setattr(planets, "FREE_SHARE", 1)
    lands = asyncio.run(prepare(api.database_url, uuid.UUID(world)))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = os.environ | {"DATABASE_URL": api.database_url, "PYTHONPATH": str(SERVER)}
    web = ["uvicorn", "--factory", "app.api.main:create_app", "--port", str(port), "--log-level", "warning"]
    with open(tmp_path / "log.txt", "w") as log:
        running = [
            subprocess.Popen([sys.executable, "-m", *what], env=env, stdout=log, stderr=log)
            for what in (web, ["app.workers.clock"])
        ]
        try:
            base = f"http://127.0.0.1:{port}/api/v1/"
            for _ in range(200):
                try:
                    httpx.get(base + "health")
                    break
                except httpx.HTTPError:
                    time.sleep(0.1)
            crowd = Crowd(base, api.database_url, world)
            asyncio.run(crowd.run(players, lands))
        finally:
            for p in running:
                p.kill()
                p.wait()
    print(f"\n{PLAYERS} players, each decides about every {THINK:.0f} s")
    slowest = {name: show(name, times) for name, times in sorted(crowd.times.items())}
    delay = show("change reaches player", crowd.delays)
    hours = api.sql("SELECT count(*) AS n FROM planet_hours")[0]["n"] - DAYS * 24
    assert not crowd.problems
    assert hours >= SECONDS // 15 - 1
    assert not api.sql("SELECT * FROM account_mismatches")
    assert all(v < 0.3 for v in slowest.values()), slowest
    assert delay < 2
