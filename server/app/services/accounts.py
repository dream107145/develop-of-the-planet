"""Registration, sign-in and sessions (doc 07)."""

import asyncio
import hashlib
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

import asyncpg
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.domain.errors import RuleError

SESSION_LIFE = timedelta(days=30)
WINDOW = timedelta(minutes=15)
FAILURES_PER_PAIR = 5  # one address trying one email
FAILURES_PER_ADDRESS = 30
FAILURES_PER_EMAIL = 100  # high, so that a stranger cannot easily lock someone out
REGISTRATIONS_PER_ADDRESS = 10

_hasher = PasswordHasher()
_unknown_user = _hasher.hash(secrets.token_hex(16))
_hashing = ThreadPoolExecutor(4)  # each hash takes 64 MB, so a flood of sign-ins must queue


@dataclass(frozen=True)
class User:
    id: UUID
    email: str
    name: str
    session: UUID


def _digest(*parts: str) -> bytes:
    return hashlib.sha256("\0".join(parts).encode()).digest()


def clean_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise RuleError("INVALID_REQUEST", "That is not a valid email address.")
    return email


def clean_name(name: str) -> str:
    name = " ".join(name.split())
    if not 3 <= len(name) <= 24 or not re.fullmatch(r"[^\W_][\w '\-]*", name):
        raise RuleError("INVALID_REQUEST", "A name has 3 to 24 letters, digits, spaces, - or '.")
    return name


async def _verify(password_hash: str, password: str) -> bool:
    def work() -> bool:
        try:
            return _hasher.verify(password_hash, password)
        except (VerificationError, InvalidHashError):
            return False

    return await asyncio.get_running_loop().run_in_executor(_hashing, work)


async def _count_attempt(pool, limits: dict[bytes, int]) -> None:
    """Record this attempt first and count second, so that parallel attempts cannot slip under a limit."""
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM attempts WHERE at < now() - interval '1 day'")
        await conn.executemany("INSERT INTO attempts (key) VALUES ($1)", [(k,) for k in limits])
        rows = await conn.fetch(
            """SELECT key, count(*) AS n FROM attempts
               WHERE key = ANY($1) AND at > now() - $2::interval GROUP BY key""",
            list(limits),
            WINDOW,
        )
    if any(r["n"] > limits[r["key"]] for r in rows):
        raise RuleError("RATE_LIMITED", "Too many attempts. Please try again in 15 minutes.")


async def _open_session(conn, user_id: UUID) -> str:
    token = secrets.token_urlsafe(32)
    await conn.execute(
        "INSERT INTO sessions (user_id, token_hash, expires_at) VALUES ($1, $2, now() + $3::interval)",
        user_id,
        _digest(token),
        SESSION_LIFE,
    )
    return token


async def register(pool, email: str, name: str, password: str, address: str) -> str:
    """Create an account and return a session token."""
    email, name = clean_email(email), clean_name(name)
    await _count_attempt(pool, {_digest("register", address): REGISTRATIONS_PER_ADDRESS})
    password_hash = await asyncio.get_running_loop().run_in_executor(_hashing, _hasher.hash, password)
    async with pool.acquire() as conn, conn.transaction():
        try:
            user_id = await conn.fetchval(
                "INSERT INTO users (email, name, password_hash) VALUES ($1, $2, $3) RETURNING id",
                email,
                name,
                password_hash,
            )
        except asyncpg.UniqueViolationError as exc:
            what = "name" if exc.constraint_name == "users_name" else "email address"
            raise RuleError("CONFLICT", f"That {what} is already in use.") from None
        return await _open_session(conn, user_id)


async def sign_in(pool, email: str, password: str, address: str) -> str:
    email = email.strip().lower()
    pair, others = _digest("pair", email, address), [_digest("address", address), _digest("email", email)]
    await _count_attempt(
        pool,
        {
            pair: FAILURES_PER_PAIR,
            others[0]: FAILURES_PER_ADDRESS,
            others[1]: FAILURES_PER_EMAIL,
        },
    )
    user = await pool.fetchrow("SELECT id, password_hash FROM users WHERE email = $1", email)
    # An unknown email takes as long as a wrong password, so timing does not show who has an account.
    good = await _verify(user["password_hash"] if user else _unknown_user, password)
    if not user or not good:
        raise RuleError("AUTHENTICATION_REQUIRED", "The email address or password is wrong.")
    async with pool.acquire() as conn, conn.transaction():
        # Only failures count: forget this pair's attempts, and this one attempt under the wider limits.
        await conn.execute("DELETE FROM attempts WHERE key = $1", pair)
        for key in others:
            await conn.execute(
                """DELETE FROM attempts WHERE ctid = (
                       SELECT ctid FROM attempts WHERE key = $1
                       ORDER BY at DESC LIMIT 1 FOR UPDATE SKIP LOCKED)""",
                key,
            )
        return await _open_session(conn, user["id"])


async def user_of(pool, token: str) -> User:
    row = await pool.fetchrow(
        """SELECT u.id, u.email, u.name, s.id AS session FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token_hash = $1 AND s.revoked_at IS NULL AND s.expires_at > now()""",
        _digest(token),
    )
    if row is None:
        raise RuleError("AUTHENTICATION_REQUIRED", "Please sign in.")
    return User(**row)


async def sign_out(pool, user: User, everywhere: bool = False) -> None:
    await pool.execute(
        """UPDATE sessions SET revoked_at = now()
           WHERE user_id = $1 AND revoked_at IS NULL AND ($3 OR id = $2)""",
        user.id,
        user.session,
        everywhere,
    )
