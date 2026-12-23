from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel, Field

from app.api.auth import CurrentUser
from app.services import claims, dashboard

router = APIRouter()


class Flag(BaseModel):
    pattern: Literal[claims.PATTERNS]
    colors: list[str] = Field(min_length=3, max_length=3)
    emblem: Literal[claims.EMBLEMS]


class Claim(BaseModel):
    country_name: str = Field(max_length=100)
    capital_name: str = Field(max_length=100)
    flag: Flag
    focus: Literal[claims.FOCUSES]


@router.post("/planets/{planet_id}/charters/{slot}/claim", status_code=201)
async def claim(
    planet_id: UUID,
    slot: int,
    body: Claim,
    user: CurrentUser,
    request: Request,
    idempotency_key: Annotated[str, Header(min_length=8, max_length=100)],
) -> dict:
    async with request.app.state.pool.acquire() as conn:
        country = await claims.claim(
            conn,
            user.id,
            planet_id,
            slot,
            idempotency_key,
            body.country_name,
            body.capital_name,
            body.flag.model_dump(),
            body.focus,
        )
        return await dashboard.dashboard(conn, user.id, country)


@router.get("/me/countries")
async def my_countries(user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return {"countries": await dashboard.my_countries(conn, user.id)}


@router.get("/countries/{country_id}/dashboard")
async def country_dashboard(country_id: UUID, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await dashboard.dashboard(conn, user.id, country_id)
