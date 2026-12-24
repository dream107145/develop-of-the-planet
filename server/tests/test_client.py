"""Plays the real game: server, real-time clock and Godot client, from sign-up to a running country.

It opens a window, so it only runs when GODOT names the Godot program. CLIENT_PICTURES keeps the screenshots.
TOUR_SLOTS=120 plays it on a larger planet.
"""

import asyncio
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from uuid import UUID

import asyncpg
import pytest
from app.content import load_catalog
from app.domain import layout
from app.repositories.planet_store import PlanetStore
from app.services import accounts, moderation, second_step
from app.services.planets import add_computers, create_planet
from test_accounts import owner
from test_claims import FLAG, claim, sound
from test_commands import call, ok

ROOT = Path(__file__).parents[2]
NAMES = ["East Reach", "Iron Vale", "Solmark", "Avaria", "Lowmere"]
COLORS = ["#b3372f", "#6d3f7d", "#1f6b45", "#d9822b", "#2c5f9e"]


async def disaster(url, planet):
    """The player's country loses its public money and its food, and its farms stop."""
    conn = await asyncpg.connect(url)
    async with conn.transaction():
        await conn.execute("SELECT FROM planets FOR UPDATE")
        store = await PlanetStore.load(conn, UUID(planet), load_catalog())
        w = store.world
        c = next(c for c in w.countries.values() if "80" in c.plots)
        w.ledger.move("disaster", c.acct("gov"), "reserve", w.ledger[c.acct("gov")])
        for res in ("food", "iron_ore"):
            w.goods.remove(c.acct("firm"), res, w.goods.have(c.acct("firm"), res), "disaster")
        c.target["farm"] = 0
        c.bld["steel_mill"] = [1, 0, 0]
        c.plots[str(layout.first_free(w, c))] = ["steel_mill", 0, 0]
        await store.save(conn)
    await conn.close()


async def surplus(url, planet):
    conn = await asyncpg.connect(url)
    async with conn.transaction():
        await conn.execute("SELECT FROM planets FOR UPDATE")
        store = await PlanetStore.load(conn, UUID(planet), load_catalog())
        w = store.world
        c = next(c for c in w.countries.values() if "80" in c.plots)
        w.goods.add(c.acct("firm"), "food", 3_000_000, "test")
        await store.save(conn)
    await conn.close()


def play(api, tmp_path, pictures, answer, steps=None, **settings):
    """Run the server, the clock and the client's tour. `answer` does what the tour asks for."""
    pictures.mkdir(parents=True, exist_ok=True)
    for old in ("ask", "steps.txt"):
        (pictures / old).unlink(missing_ok=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = os.environ | {"DATABASE_URL": api.database_url, "PYTHONPATH": str(ROOT / "server")} | settings
    env["APPDATA"] = env["XDG_DATA_HOME"] = str(tmp_path)  # where the client keeps its saved files
    web = [sys.executable, "-m", "uvicorn", "--factory", "app.api.main:create_app", "--port", str(port)]
    project = ["--path", str(ROOT / "client-godot")]
    godot = os.environ["GODOT"]
    subprocess.run([godot, "--headless", *project, "--import"], capture_output=True, timeout=120, check=True)
    logs = [open(tmp_path / f"{name}.txt", "w+") for name in ("server", "clock", "client")]
    running = []

    def start(command, log):
        running.append(subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT))
        return running[-1]

    class server:
        def start():
            server.process = start(web, logs[0])

        def stop():
            server.process.kill()
            server.process.wait()

    try:
        server.start()
        start([sys.executable, "-m", "app.workers.clock"], logs[1])
        address = f"http://127.0.0.1:{port}"
        for _ in range(100):
            try:
                urllib.request.urlopen(address + "/api/v1/health", timeout=2)
                break
            except OSError:
                time.sleep(0.1)
        tour = [
            godot,
            *project,
            "--resolution",
            "1600x900",
            "res://tests/tour.tscn",
            "--",
            address,
            str(pictures),
            *([steps] if steps else []),
        ]
        client, end = start(tour, logs[2]), time.monotonic() + 400
        request = pictures / "ask"
        while client.poll() is None and time.monotonic() < end:
            if request.exists() and (asked := request.read_text()).endswith("\n"):
                answer(server, *asked.split())
                request.unlink()
            time.sleep(0.1)
    finally:
        for process in reversed(running):
            process.kill()
            process.wait()
        text = {}
        for log in logs:
            log.seek(0)
            text[Path(log.name).stem] = log.read()
            log.close()
    steps = (pictures / "steps.txt").read_text() if (pictures / "steps.txt").exists() else "it never started"
    assert client.returncode == 0, "\n".join([steps, *(t[-3000:] for t in text.values())])
    assert "ERROR" not in text["client"], text["client"]
    assert "Traceback" not in text["server"] + text["clock"], text


@pytest.mark.skipif(not os.environ.get("GODOT"), reason="set GODOT to the Godot program to run this")
def test_first_visit_from_sign_up_to_a_running_country(api, make_planet, make_players, tmp_path):
    async def planet():
        conn = await asyncpg.connect(api.database_url)
        try:
            return str(
                await create_planet(conn, "Nova Terra", seed=1, slots=int(os.environ.get("TOUR_SLOTS", 48)))
            )
        finally:
            await conn.close()

    world, players = asyncio.run(planet()), make_players(6)
    lands = []
    for n, player in enumerate(players[:5]):
        look = FLAG | {
            "colors": [COLORS[n], "#ffffff", "#ecd09a"],
            "pattern": ["bands", "cross", "columns"][n % 3],
        }
        r = claim(api, world, 5 * n + 4, player, country_name=NAMES[n], flag=look)
        lands.append(f"countries/{r.json()['country']['id']}")

    async def neighbours():
        conn = await asyncpg.connect(api.database_url)
        try:
            return await add_computers(conn, UUID(world))
        finally:
            await conn.close()

    assert asyncio.run(neighbours()) == 3
    pictures = Path(os.environ.get("CLIENT_PICTURES", tmp_path))

    def answer(server, what, detail=""):
        """Do what the client's tour asks for."""
        if what == "take_country":
            assert claim(api, world, int(detail), players[5], country_name="Fast Land").status_code == 201
        elif what == "stop_server":
            server.stop()
        elif what == "start_server":
            server.start()
        elif what == "pass_time":
            api.sql(f"UPDATE planets SET started_at = started_at - interval '{int(detail)} hours'")
        elif what == "offers":
            for n, res, price in (
                (0, "steel", 9_100),
                (1, "steel", 9_300),
                (2, "food", 1_650),
                (3, "stone", 830),
            ):
                body = {"resource": res, "side": "sell", "lots": 60, "price_minor": price * 100, "hours": 168}
                ok(call(api, "POST", f"{lands[n]}/orders", players[n], body))
            body = {"resource": "food", "side": "buy", "lots": 40, "price_minor": 160_000, "hours": 168}
            ok(call(api, "POST", f"{lands[4]}/orders", players[4], body | {"max_total_minor": 8_000_000}))
        elif what == "contract":
            api.sql("UPDATE countries SET stage = greatest(stage, 2)")
            mine = api.sql("SELECT slot FROM charters WHERE country_name = 'Northhaven'")[0]["slot"]
            terms = {"side": "sell", "resource": "iron_ore", "lots": 5, "price_minor": 140_000, "days": 3}
            ok(
                call(
                    api,
                    "POST",
                    f"{lands[1]}/contracts",
                    players[1],
                    terms | {"partner_slot": mine},
                    "contract-1",
                )
            )
        elif what == "second_planet":
            make_planet(int(detail), seed=2, name="Terra Magna")
        elif what == "surplus":  # something for the autopilot to sell
            asyncio.run(surplus(api.database_url, world))
        elif what == "disaster":
            asyncio.run(disaster(api.database_url, world))
        elif what == "stage_three":
            api.sql("UPDATE countries SET stage = 3 WHERE plots ? '80'")

    play(api, tmp_path, pictures, answer, os.environ.get("TOUR_STEPS"))
    sound(api)
    if pictures != tmp_path:
        shutil.copy(tmp_path / "client.txt", pictures)


@pytest.mark.skipif(not os.environ.get("GODOT"), reason="set GODOT to the Godot program to run this")
def test_joining_by_invitation(api, make_planet, make_players, tmp_path):
    """Invitation, email code, new password, administrator's digits, decisions, own data and leaving."""
    world, [reporter] = make_planet(48), make_players(1)
    guest = "guest@example.com"
    pictures = Path(os.environ.get("CLIENT_PICTURES", tmp_path)) / "closed"

    def answer(_server, what):
        if what == "invitation":
            text = owner(api, accounts.invite, 1, "")[0]
        elif what in ("confirm", "recover"):  # in place of the email, which has nowhere to go here
            user = api.sql("SELECT id FROM users WHERE email = $1", guest)[0]["id"]
            text = owner(api, accounts._make_code, user, what)
        elif what == "admin":
            text = second_step.digits(owner(api, accounts.make_admin, guest), int(time.time() // 30))
        elif what == "player":
            owner(api, accounts.remove_admin, guest)
            text = "ok"
        else:
            text = "ok"
            if what == "renamed":  # the guest leads a country, and somebody reports its name
                session = make_players(1)[0]
                api.sql(
                    """UPDATE sessions SET user_id = (SELECT id FROM users WHERE email = $1)
                       WHERE id = (SELECT id FROM sessions ORDER BY created_at DESC LIMIT 1)""",
                    guest,
                )
                assert claim(api, world, 3, session, country_name="Rude Land").status_code == 201
            if what != "lifted":
                body = {"what": "country" if what == "renamed" else "player", "reason": "offensive"}
                ok(api.post(f"planets/{world}/countries/3/report", headers=reporter, json=body))
                kind = "rename" if what == "renamed" else "suspend"
                newest = api.sql("SELECT max(id) AS id FROM reports")[0]["id"]
                owner(api, moderation.decide, newest, kind, "Unkind words.")
            else:
                owner(api, moderation.undo, 2, "A mistake.")
        (pictures / "told").write_text(text)

    mail = {"INVITE_ONLY": "1", "MAIL_URL": "smtps://127.0.0.1:9", "MAIL_FROM": "game@example.com"}
    play(api, tmp_path, pictures, answer, "closed", **mail)
    assert api.sql("SELECT count(*) AS n FROM users WHERE deleted_at IS NOT NULL")[0]["n"] == 1
