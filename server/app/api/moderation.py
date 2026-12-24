from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.auth import Account, Administrator, CurrentUser
from app.services import moderation

router = APIRouter()


class Report(BaseModel):
    what: Literal[tuple(moderation.WHAT)]
    reason: Literal[tuple(moderation.REASONS)]
    note: Annotated[str, Field(max_length=moderation.LONGEST_NOTE)] = ""


class Appeal(BaseModel):
    text: Annotated[str, Field(max_length=moderation.LONGEST_APPEAL)]


@router.post("/planets/{planet_id}/countries/{slot}/report", status_code=201)
async def report(planet_id: UUID, slot: int, body: Report, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        await moderation.report(conn, user.id, planet_id, slot, body.what, body.reason, body.note)
    return {"message": "Thank you. A person will look at it."}


@router.get("/me/decisions")
async def my_decisions(user: Account, request: Request) -> dict:
    """What was decided about this player, and why. Also open to a suspended one."""
    async with request.app.state.pool.acquire() as conn:
        return {"decisions": await moderation.about(conn, user.id)}


@router.post("/me/decisions/{decision}/appeal", status_code=201)
async def appeal(decision: int, body: Appeal, user: Account, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        await moderation.appeal(conn, user.id, decision, body.text)
        return {"decisions": await moderation.about(conn, user.id)}


@router.get("/admin/moderation")
async def overview(user: Administrator, request: Request, everything: bool = False) -> dict:
    """What waits for a decision. Deciding itself needs a command on the server."""
    async with request.app.state.pool.acquire() as conn:
        return await moderation.waiting(conn, everything)
