from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, SecretStr

from app.domain.errors import RuleError
from app.services import accounts
from app.services.accounts import User

router = APIRouter()
_bearer = HTTPBearer(auto_error=False)


async def current_user(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    if credentials is None:
        raise RuleError("AUTHENTICATION_REQUIRED", "Please sign in.")
    return await accounts.user_of(request.app.state.pool, credentials.credentials)


CurrentUser = Annotated[User, Depends(current_user)]


class SignIn(BaseModel):
    email: str = Field(max_length=300)
    password: SecretStr = Field(min_length=1, max_length=128)


class Register(SignIn):
    name: str = Field(max_length=100)
    password: SecretStr = Field(min_length=10, max_length=128)


def _address(request: Request) -> str:
    # The direct connection only. Forwarded headers can be faked, so a proxy needs explicit setup first.
    return request.client.host if request.client else "unknown"


@router.post("/auth/register", status_code=201)
async def register(body: Register, request: Request) -> dict:
    password = body.password.get_secret_value()
    pool = request.app.state.pool
    return {"token": await accounts.register(pool, body.email, body.name, password, _address(request))}


@router.post("/auth/login")
async def login(body: SignIn, request: Request) -> dict:
    password = body.password.get_secret_value()
    return {"token": await accounts.sign_in(request.app.state.pool, body.email, password, _address(request))}


@router.post("/auth/logout", status_code=204)
async def logout(user: CurrentUser, request: Request) -> None:
    await accounts.sign_out(request.app.state.pool, user)


@router.post("/auth/logout-everywhere", status_code=204)
async def logout_everywhere(user: CurrentUser, request: Request) -> None:
    await accounts.sign_out(request.app.state.pool, user, everywhere=True)


@router.get("/me")
async def me(user: CurrentUser, request: Request) -> dict:
    """`practiced` says whether this player has finished the tutorial."""
    done = await request.app.state.pool.fetchval("SELECT practiced_at FROM users WHERE id = $1", user.id)
    return {"id": user.id, "email": user.email, "name": user.name, "practiced": done is not None}
