"""Applies the numbered SQL files in migrations/ in order, each in its own transaction.

Run with: python -m app.migrate
"""

import asyncio
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import asyncpg

from app.settings import load_settings

MIGRATIONS = Path(__file__).parents[2] / "migrations"
LOCK = 7_301_555  # any fixed number: two servers starting together must not migrate at once


class MigrationError(Exception):
    pass


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode()).hexdigest()


def read_migrations(directory: Path = MIGRATIONS) -> list[Migration]:
    found = []
    for path in sorted(directory.glob("*.sql")):
        match = re.fullmatch(r"(\d{4})_(\w+)", path.stem)
        if not match:
            raise MigrationError(f"bad migration file name: {path.name}")
        # read_text turns CRLF into LF, so the checksum is the same on every system
        found.append(Migration(int(match[1]), match[2], path.read_text(encoding="utf-8")))
    if [m.version for m in found] != list(range(1, len(found) + 1)):
        raise MigrationError("migration numbers must be 1, 2, 3... without gaps or repeats")
    return found


async def current_version(conn) -> int:
    if await conn.fetchval("SELECT to_regclass('schema_migrations')") is None:
        return 0
    return await conn.fetchval("SELECT coalesce(max(version), 0) FROM schema_migrations")


async def migrate(conn, migrations: list[Migration]) -> list[int]:
    """Apply what is missing and return the versions applied."""
    await conn.execute("SELECT pg_advisory_lock($1)", LOCK)
    try:
        await conn.execute(
            """CREATE TABLE IF NOT EXISTS schema_migrations (
                version integer PRIMARY KEY,
                name text NOT NULL,
                checksum text NOT NULL,
                applied_at timestamptz NOT NULL DEFAULT now()
            )"""
        )
        rows = await conn.fetch("SELECT version, checksum FROM schema_migrations")
        applied = {r["version"]: r["checksum"] for r in rows}
        known = {m.version: m.checksum for m in migrations}
        for version, checksum in sorted(applied.items()):
            if version not in known:
                raise MigrationError(f"the database has migration {version}, which this code does not")
            if known[version] != checksum:
                raise MigrationError(f"migration {version} was edited after it was applied")
        done = []
        for m in migrations:
            if m.version in applied:
                continue
            async with conn.transaction():
                await conn.execute(m.sql)
                await conn.execute(
                    "INSERT INTO schema_migrations (version, name, checksum) VALUES ($1, $2, $3)",
                    m.version,
                    m.name,
                    m.checksum,
                )
            done.append(m.version)
        return done
    finally:
        await conn.execute("SELECT pg_advisory_unlock($1)", LOCK)


async def main() -> None:
    conn = await asyncpg.connect(load_settings().database_url, timeout=10)
    try:
        done = await migrate(conn, read_migrations())
    finally:
        await conn.close()
    print(f"applied migrations: {done}" if done else "database is up to date")


if __name__ == "__main__":
    asyncio.run(main())
