import asyncio

import asyncpg
import pytest
from app.api.main import create_app
from app.domain.errors import RuleError
from app.migrate import migrate, read_migrations
from app.settings import Settings, load_settings
from fastapi.testclient import TestClient
from pydantic import BaseModel

NO_DATABASE = Settings("postgresql://nobody:hunter2@127.0.0.1:1/none")


def test_health_follows_the_database(database_url):
    async def upgrade():
        conn = await asyncpg.connect(database_url)
        await migrate(conn, read_migrations())
        await conn.close()

    with TestClient(create_app(Settings(database_url))) as client:
        before = client.get("/api/v1/health")
        assert before.status_code == 503 and before.json()["database"] == "wrong schema version"
        asyncio.run(upgrade())
        after = client.get("/api/v1/health")
        assert after.status_code == 200 and after.json()["status"] == "ok"
        assert after.headers["X-Request-ID"] != before.headers["X-Request-ID"]


def test_health_without_a_database_reveals_no_secrets():
    with TestClient(create_app(NO_DATABASE)) as client:
        r = client.get("/api/v1/health")
    assert r.status_code == 503 and r.json()["database"] == "unreachable"
    assert "hunter2" not in r.text and "hunter2" not in repr(NO_DATABASE)


class Login(BaseModel):
    password: int


@pytest.fixture
def client():
    app = create_app(NO_DATABASE)

    @app.get("/rule/{code}")
    async def rule(code: str):
        raise RuleError(code, "detail")

    @app.get("/crash")
    async def crash():
        raise ValueError("internal secret")

    @app.post("/login")
    async def login(body: Login):
        return body

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.mark.parametrize(
    "path, status, code",
    [
        ("/rule/CHARTER_UNAVAILABLE", 409, "CHARTER_UNAVAILABLE"),
        ("/rule/INSUFFICIENT_FUNDS", 422, "INSUFFICIENT_FUNDS"),
        ("/missing", 404, "NOT_FOUND"),
        ("/crash", 500, "INTERNAL"),
    ],
)
def test_errors_share_one_shape(client, path, status, code):
    r = client.get(path)
    error = r.json()["error"]
    assert (r.status_code, error["code"]) == (status, code)
    assert error["message"] and error["request_id"] == r.headers["X-Request-ID"]
    assert "secret" not in r.text


def test_invalid_input_is_not_echoed(client):
    r = client.post("/login", json={"password": "hunter2"})
    assert r.status_code == 422 and r.json()["error"]["fields"][0]["field"] == "body.password"
    assert "hunter2" not in r.text


def test_settings_prefer_the_environment(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# DATABASE_URL=no\nDATABASE_URL=postgresql://file/db?a=b\n")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert load_settings(env).database_url == "postgresql://file/db?a=b"
    monkeypatch.setenv("DATABASE_URL", "postgresql://environment/db")
    assert load_settings(env).database_url == "postgresql://environment/db"
    monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(SystemExit):
        load_settings(tmp_path / "missing")
