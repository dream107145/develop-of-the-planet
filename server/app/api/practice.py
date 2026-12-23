from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.auth import CurrentUser
from app.services import practice

router = APIRouter()


class Advance(BaseModel):
    hours: Annotated[int, Field(ge=1, le=24)]


class Read(BaseModel):
    step: int


@router.get("/practice")
async def get_practice(user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return {"practice": await practice.state(conn, user.id)}


@router.post("/practice", status_code=201)
async def start_practice(user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return {"practice": await practice.start(conn, user.id)}


@router.post("/practice/read")
async def read_step(body: Read, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return {"practice": await practice.read(conn, user.id, body.step)}


@router.post("/practice/advance")
async def advance_practice(body: Advance, user: CurrentUser, request: Request) -> dict:
    """Let hours pass on the practice planet only."""
    async with request.app.state.pool.acquire() as conn:
        return {"practice": await practice.advance(conn, user.id, body.hours)}


@router.delete("/practice", status_code=204)
async def leave_practice(user: CurrentUser, request: Request) -> None:
    async with request.app.state.pool.acquire() as conn:
        await practice.leave(conn, user.id)
