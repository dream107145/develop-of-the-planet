"""The HTTP server. Run with: python -m uvicorn --factory app.api.main:create_app"""

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager

import asyncpg
from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.middleware.gzip import GZipMiddleware

from app.api import auth, countries, errors, events, limits, moderation, owner, planets, practice
from app.domain.errors import RuleError
from app.domain.rules import Rules
from app.migrate import current_version, read_migrations
from app.services import mail
from app.settings import Settings, load_settings

log = logging.getLogger("app.api")
router = APIRouter(prefix="/api/v1")


WELCOME = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Develop of the Planet</title>
<body style="font:18px/1.6 sans-serif;max-width:36em;margin:4em auto;padding:0 1em">
<h1>Develop of the Planet</h1><p>The game server is running. The game itself opens in its own window,
not in the browser. To start both, run <code>python scripts/play.py</code> in the project folder.</p>
<p><a href="/api/v1/health">Server status</a></p></body></html>"""
INVITED = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Develop of the Planet</title>
<body style="font:18px/1.6 sans-serif;max-width:36em;margin:4em auto;padding:0 1em">
<h1>Develop of the Planet</h1><p>This is the server of a closed test. To play you need the game program and an
invitation, both from the person who runs the test.</p></body></html>"""


@router.get("/health")
async def health(request: Request):
    """200 when requests can be served; 503 when the database is unreachable or out of date."""
    needed = request.app.state.schema_version
    try:
        async with request.app.state.pool.acquire(timeout=5) as conn:
            found = await current_version(conn)
        database = "ok" if found == needed else "wrong schema version"
    except (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
        log.warning("health check cannot reach the database: %s", type(exc).__name__)
        found, database = None, "unreachable"
    ok = database == "ok"
    body = {
        "status": "ok" if ok else "unavailable",
        "database": database,
        "schema_version": found,
        "schema_version_needed": needed,
        "rules_version": Rules().version,
        "invite_only": request.app.state.settings.invite_only,
        "sends_email": bool(request.app.state.settings.mail_url),
    }
    return JSONResponse(body, 200 if ok else 503)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # min_size=0: start even while the database is down, and recover when it returns
        async with asyncpg.create_pool(settings.database_url, min_size=0, max_size=10, timeout=5) as pool:
            app.state.pool = pool
            app.state.hub = events.Hub(settings.database_url)
            listening = asyncio.create_task(app.state.hub.run())
            yield
            listening.cancel()
            await asyncio.gather(listening, return_exceptions=True)

    app = FastAPI(title="Develop of the Planet", version="0.1.0", lifespan=lifespan)
    app.state.settings, app.state.send_mail = settings, mail.send
    app.state.schema_version = len(read_migrations())
    errors.install(app)
    flood = limits.Limits() if settings.limits else None

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request.state.request_id = str(uuid.uuid4())
        try:
            if flood:
                flood.check(request)
            limits.check_size(request)
        except RuleError as error:
            return errors.problem(request, errors.STATUS[error.code], error.code, error.detail)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.get("/", include_in_schema=False)
    async def welcome() -> HTMLResponse:
        return HTMLResponse(INVITED if settings.invite_only else WELCOME)

    app.include_router(router)
    app.include_router(owner.pages)
    for module in (auth, planets, countries, practice, moderation, owner, events):
        app.include_router(module.router, prefix="/api/v1")
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    return app
