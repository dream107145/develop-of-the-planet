"""The HTTP server. Run with: python -m uvicorn --factory app.api.main:create_app"""

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager

import asyncpg
from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.gzip import GZipMiddleware

from app.api import auth, countries, errors, events, planets
from app.domain.rules import Rules
from app.migrate import current_version, read_migrations
from app.settings import Settings, load_settings

log = logging.getLogger("app.api")
router = APIRouter(prefix="/api/v1")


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
    app.state.schema_version = len(read_migrations())
    errors.install(app)

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request.state.request_id = str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    app.include_router(router)
    for module in (auth, planets, countries, events):
        app.include_router(module.router, prefix="/api/v1")
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    return app
