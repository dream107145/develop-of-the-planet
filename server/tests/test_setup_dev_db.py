import asyncio
from urllib.parse import urlsplit

import asyncpg
import pytest
from app.settings import load_settings

from scripts import setup_dev_db


def test_setup_creates_a_limited_user_and_never_overwrites(database_server, tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(setup_dev_db, "NAME", "planet_setup_test")
    s, env = urlsplit(database_server), tmp_path / ".env"
    admin = (s.hostname, s.port, s.username, s.password)

    async def go():
        await setup_dev_db.setup(*admin, env)
        conn = await asyncpg.connect(load_settings(env).database_url)
        row = await conn.fetchrow(
            "SELECT rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname = user"
        )
        assert tuple(row) == (False, False, False)
        await conn.execute("CREATE TABLE t (x int)")
        await conn.close()
        with pytest.raises(SystemExit, match="already exists"):
            await setup_dev_db.setup(*admin, env)
        with pytest.raises(SystemExit, match="already exists"):
            await setup_dev_db.setup(*admin, tmp_path / "other.env")
        assert not (tmp_path / "other.env").exists()

    async def clean():
        conn = await asyncpg.connect(database_server + "postgres")
        await conn.execute("DROP DATABASE IF EXISTS planet_setup_test WITH (FORCE)")
        await conn.execute("DROP ROLE IF EXISTS planet_setup_test")
        await conn.close()

    try:
        asyncio.run(go())
    finally:
        asyncio.run(clean())
