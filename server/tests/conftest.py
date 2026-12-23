"""Database tests run on TEST_DATABASE_URL if set (CI), otherwise on a private temporary PostgreSQL.

They never use the development database or DATABASE_URL.
"""

import asyncio
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
import uuid
from pathlib import Path

import asyncpg
import pytest


def _postgres_tools() -> Path | None:
    found = shutil.which("initdb")
    if found:
        return Path(found).parent
    places = [
        Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "PostgreSQL",
        Path("/usr/lib/postgresql"),
    ]
    versions = [d for p in places if p.is_dir() for d in p.iterdir() if d.name.isdigit()]
    for d in sorted(versions, key=lambda d: int(d.name), reverse=True):
        if list((d / "bin").glob("initdb*")):
            return d / "bin"
    return None


@pytest.fixture(scope="session")
def database_server():
    """The URL of a server, ending in "/", with rights to create databases."""
    if url := os.environ.get("TEST_DATABASE_URL"):
        yield url.rsplit("/", 1)[0] + "/"
        return
    tools = _postgres_tools()
    if tools is None:
        if os.environ.get("CI"):
            pytest.fail("CI needs a database: set TEST_DATABASE_URL")
        pytest.skip("PostgreSQL is not installed")
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "check": True, "timeout": 90}
    with tempfile.TemporaryDirectory(prefix="planet-test-db-", ignore_cleanup_errors=True) as tmp:
        data, secret, password = Path(tmp, "data"), Path(tmp, "pw"), secrets.token_hex(16)
        secret.write_text(password)
        init = ["-D", data, "-U", "tester", f"--pwfile={secret}", "-A", "scram-sha-256"]
        subprocess.run([tools / "initdb", *init, "-E", "UTF8", "--no-locale", "--no-sync"], **quiet)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        options = f"-p {port} -c listen_addresses=127.0.0.1 -c fsync=off"
        if os.name != "nt":
            options += f" -k {tmp}"
        control = [tools / "pg_ctl", "-D", data, "-w"]
        subprocess.run([*control, "-l", Path(tmp, "log"), "-o", options, "start"], **quiet)
        try:
            yield f"postgresql://tester:{password}@127.0.0.1:{port}/"
        finally:
            subprocess.run([*control, "-m", "immediate", "stop"], **quiet)


@pytest.fixture
def database_url(database_server):
    """A new, empty database for one test."""
    name = f"test_{uuid.uuid4().hex}"

    async def admin(sql):
        conn = await asyncpg.connect(database_server + "postgres")
        try:
            await conn.execute(sql)
        finally:
            await conn.close()

    asyncio.run(admin(f"CREATE DATABASE {name} TEMPLATE template0"))
    yield database_server + name
    asyncio.run(admin(f"DROP DATABASE {name} WITH (FORCE)"))


@pytest.fixture
def migrated_url(database_url):
    from app.migrate import migrate, read_migrations

    async def go():
        conn = await asyncpg.connect(database_url)
        await migrate(conn, read_migrations())
        await conn.close()

    asyncio.run(go())
    return database_url


@pytest.fixture
def api(migrated_url):
    """A test client on a new database, with a helper to run SQL."""
    from app.api.main import create_app
    from app.settings import Settings
    from fastapi.testclient import TestClient

    async def query(text, *args):
        conn = await asyncpg.connect(migrated_url)
        try:
            return await conn.fetch(text, *args)
        finally:
            await conn.close()

    with TestClient(create_app(Settings(migrated_url)), base_url="http://testserver/api/v1/") as client:
        client.sql = lambda text, *args: asyncio.run(query(text, *args))
        client.database_url = migrated_url
        yield client
