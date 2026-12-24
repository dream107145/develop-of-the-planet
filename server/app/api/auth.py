from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, SecretStr

from app.api.limits import address_of
from app.domain.errors import RuleError
from app.services import accounts
from app.services.accounts import User
from app.services.moderation import suspension

router = APIRouter()
_bearer = HTTPBearer(auto_error=False)


async def any_account(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    if credentials is None:
        raise RuleError("AUTHENTICATION_REQUIRED", "Please sign in.")
    return await accounts.user_of(request.app.state.pool, credentials.credentials)


Account = Annotated[User, Depends(any_account)]  # may be suspended, or lack a confirmed address


def check_may_play(user: User, settings) -> None:
    if settings.invite_only and not user.confirmed:
        raise RuleError("EMAIL_UNCONFIRMED", "Please confirm your email address first.")
    if text := suspension(user.suspended_until):
        raise RuleError("SUSPENDED", text)


async def current_user(user: Account, request: Request) -> User:
    check_may_play(user, request.app.state.settings)
    return user


CurrentUser = Annotated[User, Depends(current_user)]  # may play


async def administrator(user: CurrentUser) -> User:
    if user.role != "admin":
        raise RuleError("FORBIDDEN", "Only an administrator can do this.")
    return user


Administrator = Annotated[User, Depends(administrator)]
Code = Annotated[str, Field(min_length=1, max_length=40)]
NewPassword = Annotated[SecretStr, Field(min_length=10, max_length=128)]


class SignIn(BaseModel):
    email: str = Field(max_length=300)
    password: SecretStr = Field(min_length=1, max_length=128)
    digits: str = Field(default="", max_length=10)


class Register(BaseModel):
    email: str = Field(max_length=300)
    name: str = Field(max_length=100)
    password: NewPassword
    invitation: str = Field(default="", max_length=40)


class Confirm(BaseModel):
    code: Code


class Recover(BaseModel):
    email: str = Field(max_length=300)


class Reset(Recover):
    code: Code
    password: NewPassword


class Delete(BaseModel):
    password: SecretStr = Field(min_length=1, max_length=128)


def _mail(request: Request, after: BackgroundTasks, to: str, purpose: str, code: str) -> None:
    """Send it after the answer, so that nobody waits and the time taken gives nothing away."""
    settings = request.app.state.settings
    after.add_task(request.app.state.send_mail, settings.mail_url, settings.mail_from, to, purpose, code)


@router.post("/auth/register", status_code=201)
async def register(body: Register, request: Request, after: BackgroundTasks) -> dict:
    password, pool = body.password.get_secret_value(), request.app.state.pool
    closed = request.app.state.settings.invite_only
    invitation = body.invitation if closed else None
    token = await accounts.register(pool, body.email, body.name, password, address_of(request), invitation)
    if closed:
        user = await accounts.user_of(pool, token)
        _mail(request, after, user.email, "confirm", await accounts.confirmation(pool, user))
    return {"token": token}


@router.post("/auth/login")
async def login(body: SignIn, request: Request) -> dict:
    password = body.password.get_secret_value()
    pool, address = request.app.state.pool, address_of(request)
    return {"token": await accounts.sign_in(pool, body.email, password, address, body.digits)}


@router.post("/auth/confirm", status_code=204)
async def confirm(body: Confirm, user: Account, request: Request) -> None:
    await accounts.confirm(request.app.state.pool, user, body.code)


@router.post("/auth/confirm/again", status_code=204)
async def confirm_again(user: Account, request: Request, after: BackgroundTasks) -> None:
    _needs_mail(request)
    if code := await accounts.confirmation(request.app.state.pool, user):
        _mail(request, after, user.email, "confirm", code)


@router.post("/auth/recover", status_code=202)
async def recover(body: Recover, request: Request, after: BackgroundTasks) -> dict:
    """The answer is the same whether or not somebody has this address."""
    _needs_mail(request)
    if found := await accounts.recovery(request.app.state.pool, body.email, address_of(request)):
        _mail(request, after, found[0], "recover", found[1])
    return {"message": "If this address has an account, a code is on its way."}


@router.post("/auth/reset", status_code=204)
async def reset(body: Reset, request: Request) -> None:
    password = body.password.get_secret_value()
    await accounts.reset(request.app.state.pool, body.email, body.code, password, address_of(request))


def _needs_mail(request: Request) -> None:
    if not request.app.state.settings.mail_url:
        raise RuleError(
            "UNAVAILABLE", "This server sends no email. Ask the person who runs it for a recovery code."
        )


@router.post("/auth/logout", status_code=204)
async def logout(user: Account, request: Request) -> None:
    await accounts.sign_out(request.app.state.pool, user)


@router.post("/auth/logout-everywhere", status_code=204)
async def logout_everywhere(user: Account, request: Request) -> None:
    await accounts.sign_out(request.app.state.pool, user, everywhere=True)


@router.get("/me")
async def me(user: Account, request: Request) -> dict:
    """`practiced` says whether this player has finished the tutorial."""
    pool = request.app.state.pool
    done = await pool.fetchval("SELECT practiced_at FROM users WHERE id = $1", user.id)
    decisions = await pool.fetchval(
        "SELECT count(*) FROM decisions WHERE about = $1 AND kind IN ('rename', 'suspend')", user.id
    )
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "practiced": done is not None,
        "confirmed": user.confirmed or not request.app.state.settings.invite_only,
        "admin": user.role == "admin",
        "suspended": suspension(user.suspended_until),
        "decisions": decisions,
    }


@router.get("/me/data")
async def my_data(user: Account, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await accounts.own_data(conn, user)


@router.post("/me/delete", status_code=204)
async def delete_me(body: Delete, user: Account, request: Request) -> None:
    await accounts.delete(request.app.state.pool, user, body.password.get_secret_value())
