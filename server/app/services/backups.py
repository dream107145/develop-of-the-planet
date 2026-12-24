"""Backups of the whole database, and proof that they can be restored.

A backup is two files: planet-TIME.dump, and planet-TIME.json, which says what must be in it. The second one
is written last, so a backup without it is unfinished and never used.
"""

import asyncio
import hashlib
import json
import logging
import os
import shutil
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import unquote, urlsplit

import asyncpg

from app.migrate import current_version, migrate, read_migrations
from app.services import soundness
from app.services.planet_time import moment_of
from app.services.planets import update_rules

log = logging.getLogger("app.backups")
TIME = "%Y%m%dT%H%M%SZ"
KEEP_ALL = timedelta(days=1)
KEEP_DAILY = timedelta(days=30)
LONGEST = 1800  # seconds for one program


class BackupError(Exception):
    pass


# --- programs


def tool(name: str) -> str:
    """The newest PostgreSQL program of this name: an older one cannot read a newer server."""
    windows = Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "PostgreSQL"
    found = [
        p
        for place in (windows, Path("/usr/lib/postgresql"))
        for p in place.glob(f"*/bin/{name}*")
        if p.stem == name and p.parts[-3].isdigit()
    ]
    if found:
        return str(max(found, key=lambda p: int(p.parts[-3])))
    if on_path := shutil.which(name):
        return on_path
    raise BackupError(f"The program {name} is not installed.")


def _run(command: list[str], password: str = "") -> None:
    env = os.environ | ({"PGPASSWORD": password} if password else {})  # never visible in a list of programs
    try:
        done = subprocess.run(command, env=env, capture_output=True, timeout=LONGEST)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BackupError(f"{Path(command[0]).stem}: {type(exc).__name__}") from exc
    if done.returncode:
        said = done.stderr.decode(errors="replace").strip()[-500:]
        raise BackupError(f"{Path(command[0]).stem} failed with code {done.returncode}: {said}")


def _connection(url: str) -> tuple[list[str], str, str]:
    """The options for a PostgreSQL program, the password, and the name of the database."""
    u = urlsplit(url)
    options = ["-w", "-h", u.hostname, "-p", str(u.port or 5432), "-U", unquote(u.username)]
    return options, unquote(u.password or ""), u.path[1:]


def _with_database(url: str, name: str) -> str:
    return urlsplit(url)._replace(path=f"/{name}").geturl()


# --- making


async def _contents(conn) -> dict:
    """What a restored copy must have: the rows of every table, and where every planet stands."""
    tables = await conn.fetch(
        """SELECT c.relname AS name FROM pg_class c
           WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace
           AND NOT EXISTS (SELECT FROM pg_depend d
                           WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid AND d.deptype = 'e')
           ORDER BY 1"""
    )
    planets = await conn.fetch("SELECT id, minute, version FROM planets ORDER BY id")
    return {
        "schema_version": await current_version(conn),
        "rows": {t["name"]: await conn.fetchval(f'SELECT count(*) FROM "{t["name"]}"') for t in tables},
        "planets": {str(p["id"]): [p["minute"], p["version"]] for p in planets},
    }


def _digest(file: Path) -> str:
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


async def make(url: str, folder: Path, now: datetime | None = None) -> Path:
    """One backup of one moment, while everybody goes on playing. Returns the dump file."""
    folder.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now(UTC)
    file = folder / f"planet-{now.strftime(TIME)}.dump"
    if file.exists():
        raise BackupError(f"{file.name} already exists.")
    part, (options, password, name) = file.with_suffix(".part"), _connection(url)
    conn = await asyncpg.connect(url, timeout=10)
    try:
        # The program and the counting see the same moment.
        async with conn.transaction(isolation="repeatable_read", readonly=True):
            moment = await conn.fetchval("SELECT pg_export_snapshot()")
            contents = await _contents(conn)
            # PostGIS brings this table along; the users of the real server may not write to it.
            leave = "--exclude-table-data=public.spatial_ref_sys"
            dump = [tool("pg_dump"), *options, "-Fc", leave, f"--snapshot={moment}", "-f", str(part), name]
            await asyncio.to_thread(_run, dump, password)
        await asyncio.to_thread(_run, [tool("pg_restore"), "-l", str(part)])  # can it be read at all?
        with part.open("rb+") as f:
            os.fsync(f.fileno())
        about = {
            "taken_at": now.isoformat(),
            "bytes": part.stat().st_size,
            "sha256": _digest(part),
            **contents,
        }
        part.replace(file)
        half = file.with_suffix(".half")
        half.write_text(json.dumps(about, indent=1), encoding="utf-8")
        half.replace(file.with_suffix(".json"))
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    finally:
        await conn.close()
    return file


def finished(folder: Path) -> list[tuple[datetime, Path]]:
    """All complete backups, oldest first."""
    out = []
    for about in folder.glob("planet-*.json"):
        file = about.with_suffix(".dump")
        try:
            taken = datetime.strptime(about.stem, f"planet-{TIME}").replace(tzinfo=UTC)
        except ValueError:
            continue  # somebody else's file
        if file.exists():
            out.append((taken, file))
    return sorted(out)


def prune(folder: Path, now: datetime | None = None) -> list[str]:
    """Keep everything of the last day, one a day for 30 days, and always the newest."""
    now, gone = now or datetime.now(UTC), []
    backups = finished(folder)
    last_of_day = {taken.date(): file for taken, file in backups}
    for taken, file in backups[:-1]:
        age = now - taken
        if age <= KEEP_ALL or (age <= KEEP_DAILY and last_of_day[taken.date()] == file):
            continue
        file.with_suffix(".json").unlink()  # first, so that a half deleted backup is never used
        file.unlink()
        gone.append(file.name)
    for broken in (*folder.glob("planet-*.part"), *folder.glob("planet-*.half")):  # after a power cut
        if now - datetime.fromtimestamp(broken.stat().st_mtime, UTC) > KEEP_ALL:
            broken.unlink()
    return gone


def copy(folder: Path, to: str) -> None:
    """Bring the folder to another place with rsync, for example user@host:backups.

    What was cleared up here disappears there too, but only a few files at a time: somebody who empties this
    folder does not empty the other one at once, and the failure is reported.
    """
    rsync = shutil.which("rsync")
    if not rsync:
        raise BackupError("The program rsync is not installed.")
    only = ["--include=planet-*.dump", "--include=planet-*.json", "--exclude=*"]
    _run([rsync, "-a", "--delete", "--max-delete=10", "--timeout=120", *only, f"{folder}/", to])


# --- restoring


async def restore(url: str, file: Path) -> dict:
    """Fill an empty database from a backup and check it. Never touches a database that holds something."""
    about = json.loads(file.with_suffix(".json").read_text(encoding="utf-8"))
    if _digest(file) != about["sha256"]:
        raise BackupError(f"{file.name} was damaged after it was made. Use another backup.")
    options, password, name = _connection(url)
    conn = await asyncpg.connect(url, timeout=10)
    try:
        if (await conn.fetchval("SELECT to_regclass('schema_migrations')")) is not None:
            raise BackupError(f"The database {name} is not empty. Nothing was changed.")
        how = ["--no-owner", "--no-acl", "--no-comments", "--exit-on-error", "--single-transaction"]
        await asyncio.to_thread(_run, [tool("pg_restore"), *options, *how, "-d", name, str(file)], password)
        found = await _contents(conn)
        if different := [k for k in found if found[k] != about[k]]:
            raise BackupError(f"The restored copy differs from the original: {', '.join(different)}.")
        if wrong := await soundness.wrong(conn):
            raise BackupError("The restored sums are wrong: " + "; ".join(wrong))
    finally:
        await conn.close()
    return about


async def drill(url: str, file: Path) -> dict:
    """Restore a backup into a second database, let its planets live for an hour, and delete it again."""
    from app.workers.clock import Clock

    began, name = time.monotonic(), f"{_connection(url)[2]}_drill"
    copy_url = _with_database(url, name)
    server = await asyncpg.connect(url, timeout=10)
    try:
        await server.execute(
            f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'
        )  # left by a drill that broke off
        await server.execute(f'CREATE DATABASE "{name}"')
        try:
            about = await restore(copy_url, file)
            restored = time.monotonic() - began
            conn = await asyncpg.connect(copy_url, timeout=10)
            try:
                await migrate(conn, read_migrations())
                await update_rules(conn)
                clock, planets = (
                    Clock(),
                    await conn.fetch("SELECT * FROM planets WHERE practice_user IS NULL"),
                )
                for p in planets:
                    if not await clock.advance(conn, p["id"], moment_of(p, p["minute"] + 60)):
                        raise BackupError(f"{p['name']} does not go on after being restored.")
                if wrong := await soundness.wrong(conn):
                    raise BackupError("The sums are wrong an hour later: " + "; ".join(wrong))
            finally:
                await conn.close()
        finally:
            await server.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    finally:
        await server.close()
    return {
        "backup": file.name,
        "taken_at": about["taken_at"],
        "rows": sum(about["rows"].values()),
        "planets": len(planets),
        "restore_seconds": round(restored, 1),
        "seconds": round(time.monotonic() - began, 1),
    }
