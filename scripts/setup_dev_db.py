"""Creates the development database and its own user on a local PostgreSQL, then writes .env.

Run it yourself in a terminal: python scripts/setup_dev_db.py
It asks for the PostgreSQL administrator password, uses it once and does not store it.
It only creates new things. If the user, the database or .env already exists, it stops.
"""

import argparse
import asyncio
import getpass
import secrets
from pathlib import Path

import asyncpg

NAME = "develop_planet_dev"
ENV_FILE = Path(__file__).parents[1] / ".env"


async def setup(host: str, port: int, admin: str, admin_password: str, env_file: Path = ENV_FILE) -> None:
    if env_file.exists():
        raise SystemExit(f"{env_file} already exists. Nothing was changed.")
    server = {"host": host, "port": port, "user": admin, "password": admin_password, "timeout": 10}
    conn = await asyncpg.connect(database="postgres", **server)
    try:
        role = await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", NAME)
        database = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", NAME)
        if role or database:
            raise SystemExit(f"A user or database named {NAME} already exists. Nothing was changed.")
        password = secrets.token_hex(24)
        await conn.execute(f"CREATE ROLE {NAME} LOGIN PASSWORD '{password}'")
        await conn.execute(f"CREATE DATABASE {NAME} OWNER {NAME} ENCODING 'UTF8' TEMPLATE template0")
        await conn.execute(f"REVOKE ALL ON DATABASE {NAME} FROM PUBLIC")
    finally:
        await conn.close()
    env_file.write_text(
        f"DATABASE_URL=postgresql://{NAME}:{password}@{host}:{port}/{NAME}\n", encoding="utf-8"
    )
    print(f"Created user and database {NAME}, and wrote {env_file.name}.")

    conn = await asyncpg.connect(database=NAME, **server)
    try:
        if await conn.fetchval("SELECT 1 FROM pg_available_extensions WHERE name = 'postgis'"):
            await conn.execute("CREATE EXTENSION IF NOT EXISTS postgis")
            print("PostGIS is enabled.")
        else:
            print("PostGIS is not installed yet. The map milestone (F3) will need it.")
    finally:
        await conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--admin", default="postgres")
    args = parser.parse_args()
    entered = getpass.getpass(f"PostgreSQL password for {args.admin}: ")
    asyncio.run(setup(args.host, args.port, args.admin, entered))
