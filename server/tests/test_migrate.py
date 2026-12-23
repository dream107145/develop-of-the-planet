import asyncio

import asyncpg
import pytest
from app.migrate import Migration, MigrationError, current_version, migrate, read_migrations


def run(url, work):
    async def go():
        conn = await asyncpg.connect(url)
        try:
            return await work(conn)
        finally:
            await conn.close()

    return asyncio.run(go())


def test_migrations_apply_once(database_url):
    async def work(conn):
        assert await current_version(conn) == 0
        first = await migrate(conn, read_migrations())
        return first, await migrate(conn, read_migrations()), await current_version(conn)

    first, second, version = run(database_url, work)
    assert first == [m.version for m in read_migrations()] and second == [] and version == len(first)


def test_two_servers_migrating_together(database_url):
    async def go():
        conns = [await asyncpg.connect(database_url) for _ in range(4)]
        try:
            return await asyncio.gather(*(migrate(c, read_migrations()) for c in conns))
        finally:
            for c in conns:
                await c.close()

    results = asyncio.run(go())
    assert sorted(map(len, results)) == [0, 0, 0, len(read_migrations())]


def test_failed_migration_leaves_nothing_behind(database_url):
    good = Migration(1, "good", "CREATE TABLE a (x int)")
    bad = Migration(2, "bad", "CREATE TABLE b (x int); SELECT 1/0")

    async def work(conn):
        with pytest.raises(asyncpg.DivisionByZeroError):
            await migrate(conn, [good, bad])
        return await current_version(conn), await conn.fetchval("SELECT to_regclass('b')")

    assert run(database_url, work) == (1, None)


def test_edited_or_unknown_migrations_are_refused(database_url):
    one, two = Migration(1, "one", "SELECT 1"), Migration(2, "two", "SELECT 2")

    async def work(conn):
        await migrate(conn, [one, two])
        with pytest.raises(MigrationError, match="edited"):
            await migrate(conn, [one, Migration(2, "two", "SELECT 3")])
        with pytest.raises(MigrationError, match="does not"):
            await migrate(conn, [one])

    run(database_url, work)


@pytest.mark.parametrize("names", [["0001_a", "0003_b"], ["0001_a", "0001_b"], ["first"]])
def test_bad_file_names_are_refused(tmp_path, names):
    for name in names:
        (tmp_path / f"{name}.sql").write_text("SELECT 1")
    with pytest.raises(MigrationError):
        read_migrations(tmp_path)


def test_rule_sets_cannot_be_changed(database_url):
    async def work(conn):
        await migrate(conn, read_migrations())
        await conn.execute("INSERT INTO rule_sets (hash, version, config) VALUES ('h', 'v', '{}')")
        for sql in ("UPDATE rule_sets SET version = 'x'", "DELETE FROM rule_sets"):
            with pytest.raises(asyncpg.RaiseError):
                await conn.execute(sql)

    run(database_url, work)
