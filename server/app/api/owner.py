"""The owner's page: /owner. The page itself holds nothing; its numbers need an administrator's session."""

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse

from app.api.auth import Administrator
from app.services import overview

router = APIRouter()
pages = APIRouter(include_in_schema=False)
FOLDER = Path(__file__).parents[1] / "pages"
SAFE = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
    "form-action 'none'; base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-cache",
}


@router.get("/admin/overview")
async def admin_overview(user: Administrator, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await overview.overview(conn)


@router.get("/watch")
async def watch(request: Request) -> JSONResponse:
    """200 while everything is fine, else 503. Says no more, because anybody can ask."""
    async with request.app.state.pool.acquire() as conn:
        well = await overview.all_well(conn)
    return JSONResponse({"status": "ok" if well else "problem"}, 200 if well else 503)


def _serve(path: str, name: str) -> None:
    @pages.get(path)
    async def page() -> FileResponse:
        return FileResponse(FOLDER / name, headers=SAFE)


for _path, _name in (("/owner", "owner.html"), ("/owner.js", "owner.js"), ("/owner.css", "owner.css")):
    _serve(_path, _name)
