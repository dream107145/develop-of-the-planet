from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.services import planets, rankings

router = APIRouter()


@router.get("/planets")
async def list_planets(request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return {"planets": await planets.list_planets(conn)}


@router.get("/planets/{planet_id}/map")
async def planet_map(planet_id: UUID, request: Request, response: Response) -> dict:
    async with request.app.state.pool.acquire() as conn:
        result = await planets.planet_map(conn, planet_id)
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return result


@router.get("/planets/{planet_id}/charters")
async def charters(planet_id: UUID, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await planets.charters(conn, planet_id)


@router.get("/planets/{planet_id}/rankings")
async def planet_rankings(planet_id: UUID, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await rankings.rankings(conn, planet_id)


@router.get("/planets/{planet_id}/countries/{slot}/profile")
async def country_profile(planet_id: UUID, slot: int, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await rankings.profile(conn, planet_id, slot)
