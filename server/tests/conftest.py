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
from contextlib import contextmanager
from functools import partial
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
    with private_server(tools) as url:
        yield url


@contextmanager
def private_server(tools: Path):
    """A PostgreSQL that nobody else uses, deleted afterwards."""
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


async def _admin(server: str, *commands: str) -> None:
    conn = await asyncpg.connect(server + "postgres")
    try:
        for sql in commands:
            await conn.execute(sql)
    finally:
        await conn.close()


def _database(server: str, template: str):
    name = f"test_{uuid.uuid4().hex}"
    asyncio.run(_admin(server, f"CREATE DATABASE {name} TEMPLATE {template}"))
    yield server + name
    asyncio.run(_admin(server, f"DROP DATABASE {name} WITH (FORCE)"))


@pytest.fixture
def database_url(database_server):
    """A new, empty database for one test."""
    yield from _database(database_server, "template0")


@pytest.fixture(scope="session")
def template(database_server):
    """A migrated database that tests copy, which is much faster than migrating every time."""
    from app.migrate import migrate, read_migrations

    name = f"template_{uuid.uuid4().hex}"

    async def prepare():
        await _admin(database_server, f"CREATE DATABASE {name} TEMPLATE template0")
        conn = await asyncpg.connect(database_server + name)
        await migrate(conn, read_migrations())
        await conn.close()

    asyncio.run(prepare())
    yield name
    asyncio.run(_admin(database_server, f"DROP DATABASE {name} WITH (FORCE)"))


@pytest.fixture
def migrated_url(database_server, template):
    yield from _database(database_server, template)


@pytest.fixture
def api(migrated_url):
    from app.settings import Settings

    yield from _client(Settings(migrated_url, limits=False))


@pytest.fixture
def closed_api(migrated_url):
    """A server as for the alpha: invitations, checked addresses and limits. `mails` holds what it sent."""
    from app.settings import Settings

    yield from _client(Settings(migrated_url, True, "smtps://mail.example.com", "game@example.com"))


def _client(settings):
    """A test client on a new database, with a helper to run SQL."""
    from app.api.main import create_app
    from fastapi.testclient import TestClient

    async def query(text, *args):
        conn = await asyncpg.connect(settings.database_url)
        try:
            return await conn.fetch(text, *args)
        finally:
            await conn.close()

    with TestClient(create_app(settings), base_url="http://testserver/api/v1/") as client:
        client.sql = lambda text, *args: asyncio.run(query(text, *args))
        client.database_url, client.mails = settings.database_url, []
        client.app.state.send_mail = lambda _url, _from, *mail: client.mails.append(mail)
        yield client


@pytest.fixture
def make_planet(api, make_planet_on):
    """Create a planet on the test client's database: make_planet(slots=3) returns its id."""
    return partial(make_planet_on, api)


@pytest.fixture
def make_planet_on():
    from app.services.planets import create_planet

    def make(api, slots=3, seed=1, name="Nova Terra", **more):
        async def go():
            conn = await asyncpg.connect(api.database_url)
            try:
                return str(await create_planet(conn, name, seed, slots, **more))
            finally:
                await conn.close()

        return asyncio.run(go())

    return make


@pytest.fixture
def make_players(api, make_players_on):
    """Signed-in players, made directly in the database to skip slow password hashing and sign-up limits."""
    return partial(make_players_on, api)


@pytest.fixture
def make_players_on():
    from app.services.accounts import _digest

    def make(api, count):
        headers = []
        for _ in range(count):
            token = secrets.token_hex(8)
            api.sql(
                """WITH u AS (INSERT INTO users (email, name, password_hash)
                              VALUES ($1, $2, 'x') RETURNING id)
                   INSERT INTO sessions (user_id, token_hash, expires_at)
                   SELECT id, $3, now() + interval '1 day' FROM u""",
                f"{token}@example.com",
                f"Player {token}",
                _digest(token),
            )
            headers.append({"Authorization": f"Bearer {token}"})
        return headers

    return make
