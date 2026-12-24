"""Backups, the restore drill, and the database users of the real server (Stage 5, J5; doc 12)."""

import asyncio
import json
import os
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import asyncpg
import pytest
from app.migrate import migrate, read_migrations
from app.repositories.planet_store import PlanetStore
from app.services import backups, soundness
from app.services.backups import BackupError
from app.services.planets import add_computers, create_planet
from app.settings import Settings
from app.workers import backup, clock
from conftest import _postgres_tools, private_server
from test_accounts import owner
from test_claims import claim

ROOT = Path(__file__).parents[2]


@pytest.fixture
def played(api, make_planet, make_players):
    """Two players' countries after 30 planet hours."""
    api.planet, api.players = make_planet(4), make_players(2)
    for n, player in enumerate(api.players):
        assert claim(api, api.planet, n, player, country_name=f"Land {n}").status_code == 201
    advance(api, 30)
    return api


def advance(api, hours):
    async def go(conn):
        start = await conn.fetchval("SELECT started_at + minute * interval '1 minute' FROM planets")
        c = clock.Clock()
        while await c.run_due(conn, start + timedelta(hours=hours)):
            pass

    owner(api, go)


def make(api, folder, **more):
    return asyncio.run(backups.make(api.database_url, folder, **more))


async def empty_copy(url, name):
    conn = await asyncpg.connect(url)
    await conn.execute(f'CREATE DATABASE "{name}" TEMPLATE template0')
    await conn.close()
    return backups._with_database(url, name)


async def drop(url, name):
    conn = await asyncpg.connect(url)
    await conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    await conn.close()


def test_a_restored_planet_is_identical_and_lives_on(played, tmp_path):
    file = make(played, tmp_path)
    advance(played, 5)  # what happens later is not in the backup, and does not disturb it
    name = urlsplit(played.database_url).path[1:] + "_copy"

    async def go():
        from app.content import load_catalog

        url = await empty_copy(played.database_url, name)
        try:
            about = await backups.restore(url, file)
            with pytest.raises(BackupError, match="not empty"):
                await backups.restore(url, file)
            conn, original = await asyncpg.connect(url), await asyncpg.connect(played.database_url)
            copy = await PlanetStore.load(conn, played.planet, load_catalog())
            assert copy.world.minute == 30 * 60 and about["planets"][played.planet][0] == 30 * 60
            for _ in range(5):
                await copy.advance_hour(conn)
            now = await PlanetStore.load(original, played.planet, load_catalog())
            assert copy.world.state_hash == now.world.state_hash  # as if nothing had happened
            with pytest.raises(asyncpg.RaiseError):  # history is protected in the copy too
                await conn.execute("DELETE FROM ledger_postings")
            await conn.close()
            await original.close()
        finally:
            await drop(played.database_url, name)

    asyncio.run(go())


def test_a_drill_leaves_nothing_behind(played, tmp_path):
    before = played.sql("SELECT minute, version FROM planets")
    done = asyncio.run(backups.drill(played.database_url, make(played, tmp_path)))
    assert done["planets"] == 1 and done["rows"] > 1000
    assert played.sql("SELECT minute, version FROM planets") == before
    assert not played.sql("SELECT FROM pg_database WHERE datname = current_database() || '_drill'")


def test_a_damaged_or_wrong_backup_is_refused(played, tmp_path):
    file = make(played, tmp_path)
    about = file.with_suffix(".json")
    right = json.loads(about.read_text())
    about.write_text(json.dumps(right | {"rows": right["rows"] | {"users": 7}}))
    with pytest.raises(BackupError, match="differs from the original: rows"):
        asyncio.run(backups.drill(played.database_url, file))
    about.write_text(json.dumps(right))
    data = bytearray(file.read_bytes())
    data[len(data) // 2] ^= 1
    file.write_bytes(data)
    with pytest.raises(BackupError, match="damaged"):
        asyncio.run(backups.drill(played.database_url, file))
    assert not played.sql("SELECT FROM pg_database WHERE datname = current_database() || '_drill'")


def test_wrong_sums_are_found(played):
    def wrong():
        return owner(played, soundness.wrong)

    assert wrong() == []
    played.sql("UPDATE accounts SET balance = balance + 5 WHERE name = 'c000:gov'")
    found = "\n".join(wrong())
    assert "account c000:gov differs from its history by 5" in found and "5 minor units too much" in found
    played.sql("UPDATE accounts SET balance = balance - 5 WHERE name = 'c000:gov'")
    played.sql(
        "UPDATE inventories SET available = available + 1 WHERE actor = 'c000:firm' AND resource = 'food'"
    )
    assert "the amount of food" in "\n".join(wrong())
    played.sql(
        "UPDATE inventories SET available = available - 1 WHERE actor = 'c000:firm' AND resource = 'food'"
    )
    played.sql("DELETE FROM planet_hours WHERE minute = 600")
    assert "29 hours are recorded" in "\n".join(wrong())


def test_new_money_is_found(played):
    """Even if it is booked properly: money is made once, with the planet."""
    planet = "(SELECT id FROM planets)"
    played.sql(f"INSERT INTO ledger_transactions VALUES ({planet}, 9999999, 1800, 'gift')")
    played.sql(
        f"""INSERT INTO ledger_postings VALUES ({planet}, 9999999, 'genesis', -100),
                                               ({planet}, 9999999, 'c000:gov', 100)"""
    )
    played.sql("UPDATE accounts SET balance = balance + 100 WHERE name = 'c000:gov'")
    played.sql("UPDATE accounts SET balance = balance - 100 WHERE name = 'genesis'")
    assert owner(played, soundness.wrong) == ["Nova Terra: new money was created by 'gift'"]


def test_what_is_kept(tmp_path):
    now, times = datetime(2027, 3, 31, 12, 5, tzinfo=UTC), []
    for minutes in range(0, 40 * 24 * 60, 120):
        taken = now - timedelta(minutes=minutes)
        times.append(taken)
        for end in (".dump", ".json"):
            (tmp_path / f"planet-{taken.strftime(backups.TIME)}{end}").write_text("x")
    (tmp_path / "planet-20200101T000000Z.dump").write_text("unfinished")
    backups.prune(tmp_path, now)
    left = [t for t, _ in backups.finished(tmp_path)]
    assert [t for t in left if now - t <= timedelta(days=1)] == sorted(
        t for t in times if now - t <= backups.KEEP_ALL
    )
    older = [t for t in left if now - t > timedelta(days=1)]
    assert len(older) == len({t.date() for t in older}) and len(older) in (29, 30)
    assert backups.prune(tmp_path, now) == []
    backups.prune(tmp_path, now + timedelta(days=400))
    assert [t for t, _ in backups.finished(tmp_path)] == [now]  # the last one is never thrown away


def test_a_round_notes_what_worked_and_what_did_not(played, tmp_path, monkeypatch):
    settings = Settings(played.database_url, backup_folder=str(tmp_path), backup_copy_to="away:backups")
    copied = []
    monkeypatch.setattr(backups, "copy", lambda folder, to: copied.append(to))
    assert asyncio.run(backup.round_(settings, tmp_path))
    status = backup.status_of(tmp_path)
    assert copied == ["away:backups"] and status["copy_error"] is None
    assert status["drill"]["what"]["planets"] == 1  # the first round also proves that restoring works
    assert not backup.drill_is_due(status, datetime.now(UTC) + timedelta(days=6))
    assert backup.drill_is_due(status, datetime.now(UTC) + timedelta(days=7))

    def lost(_folder, _to):
        raise BackupError("rsync failed with code 255: no route")

    monkeypatch.setattr(backups, "copy", lost)
    for file in list(tmp_path.glob("planet-*")):  # as if some time had passed
        file.rename(tmp_path / f"planet-20261201T000000Z{file.suffix}")
    (tmp_path / "planet-old.json").write_text("not ours")
    assert not asyncio.run(backup.round_(settings, tmp_path))
    after = backup.status_of(tmp_path)
    assert "no route" in after["copy_error"] and after["copy"] == status["copy"]
    broken = Settings("postgresql://nobody:x@127.0.0.1:1/none", backup_folder=str(tmp_path))
    assert not asyncio.run(backup.round_(broken, tmp_path))
    assert backup.status_of(tmp_path)["backup_error"] and not list(tmp_path.glob("*.part"))


@pytest.mark.skipif(not shutil.which("rsync"), reason="rsync is not installed")
def test_copying_to_a_second_place(tmp_path):
    here, there = tmp_path / "here", tmp_path / "there"
    here.mkdir()
    for n in range(12):
        (here / f"planet-{n}.dump").write_text("x")
    (here / "status.json").write_text("{}")
    backups.copy(here, str(there))
    assert len(list(there.iterdir())) == 12  # only backups
    for n in range(12):
        (here / f"planet-{n}.dump").unlink()
    with pytest.raises(BackupError):
        backups.copy(here, str(there))
    assert len(list(there.iterdir())) == 2


def _bash() -> str | None:
    git = Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Git/bin/bash.exe"  # not the one of WSL
    return str(git) if git.exists() else shutil.which("bash")


def test_the_database_users_of_the_real_server(tmp_path):
    """deploy/create_users.sh: the game cannot do more than play, and the backups cannot change the game."""
    tools = _postgres_tools()
    if tools is None or not list(tools.parent.glob("**/postgis.control")) or not _bash():
        pytest.skip("needs PostgreSQL with PostGIS, and bash")
    with private_server(tools) as url:
        admin = urlsplit(url)
        env = os.environ | {
            "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
            "POSTGRES_USER": admin.username,
            "PGHOST": admin.hostname,
            "PGPORT": str(admin.port),
            "PGPASSWORD": admin.password,
            "GAME_PASSWORD": "play",
            "KEEPER_PASSWORD": "keep",
        }
        subprocess.run(
            [_bash(), (ROOT / "deploy/create_users.sh").as_posix()], env=env, check=True, timeout=60
        )
        place = f"@{admin.hostname}:{admin.port}/planet"
        game, keeper = f"postgresql://game:play{place}", f"postgresql://keeper:keep{place}"

        async def go():
            conn = await asyncpg.connect(game)
            await migrate(conn, read_migrations())
            planet = await create_planet(conn, "Alpha", 5, 8, computers=4, speed=4)
            await add_computers(conn, planet)
            for sql in ("CREATE DATABASE more", "CREATE ROLE more"):
                with pytest.raises(asyncpg.InsufficientPrivilegeError):
                    await conn.execute(sql)
            await conn.close()
            reader = await asyncpg.connect(keeper)
            for sql in ("UPDATE planets SET speed = 9", "DELETE FROM users", "CREATE TABLE x (y int)"):
                with pytest.raises(asyncpg.InsufficientPrivilegeError):
                    await reader.execute(sql)
            await reader.close()

        asyncio.run(go())
        settings = Settings(keeper, backup_folder=str(tmp_path))
        assert asyncio.run(backup.round_(settings, tmp_path))
        status = backup.status_of(tmp_path)
        assert status["drill_error"] is None and status["drill"]["what"]["planets"] == 1

        async def disaster():
            """The way the guide restores a lost server: as the game's own user, into a new database."""
            conn = await asyncpg.connect(url + "postgres")
            await conn.execute("DROP DATABASE planet WITH (FORCE)")
            await conn.execute("CREATE DATABASE planet OWNER game")
            await conn.close()
            await backups.restore(game, backups.finished(tmp_path)[-1][1])
            conn = await asyncpg.connect(game)
            assert await migrate(conn, read_migrations()) == []
            assert await conn.fetchval("SELECT count(*) FROM countries") == 4
            await conn.close()

        asyncio.run(disaster())
