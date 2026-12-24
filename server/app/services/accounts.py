"""Registration, invitations, sign-in, recovery, sessions and a player's own data (doc 07)."""

import asyncio
import hashlib
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

import asyncpg
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.domain.errors import RuleError
from app.services import second_step

SESSION_LIFE = timedelta(days=30)
ADMIN_SESSION_LIFE = timedelta(hours=12)
CODE_LIFE = timedelta(hours=1)
WINDOW = timedelta(minutes=15)
FAILURES_PER_PAIR = 5  # one address trying one email
FAILURES_PER_ADDRESS = 30
FAILURES_PER_EMAIL = 100  # high, so that a stranger cannot easily lock someone out
REGISTRATIONS_PER_ADDRESS = 10
CODES_PER_PERSON = 3  # emails with a code
CODES_PER_ADDRESS = 10
CODE_FAILURES = 5
LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # without those that look alike
OFFICIAL = re.compile(r"\b(admin|administrator|moderator|support|system|official|former player)\b", re.I)

_hasher = PasswordHasher()
_unknown_user = _hasher.hash(secrets.token_hex(16))
_hashing = ThreadPoolExecutor(4)  # each hash takes 64 MB, so a flood of sign-ins must queue


@dataclass(frozen=True)
class User:
    id: UUID
    email: str
    name: str
    session: UUID
    role: str
    confirmed: bool
    suspended_until: datetime | None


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


def new_code(length: int) -> str:
    """Easy to read aloud and to type, in groups of four."""
    code = "".join(secrets.choice(LETTERS) for _ in range(length))
    return "-".join(code[n : n + 4] for n in range(0, length, 4))


def _typed(code: str) -> str:
    return re.sub(r"[\s-]", "", code).upper()


async def _open_session(conn, user_id: UUID, life: timedelta = SESSION_LIFE) -> str:
    token = secrets.token_urlsafe(32)
    await conn.execute(
        "INSERT INTO sessions (user_id, token_hash, expires_at) VALUES ($1, $2, now() + $3::interval)",
        user_id,
        _digest(token),
        life,
    )
    return token


async def register(
    pool, email: str, name: str, password: str, address: str, invitation: str | None = None
) -> str:
    """Create an account and return a session token. `invitation` is None where nobody needs one."""
    email, name = clean_email(email), clean_name(name)
    if OFFICIAL.search(name):
        raise RuleError("INVALID_REQUEST", "That name sounds as if you ran the game. Please choose another.")
    await _count_attempt(pool, {_digest("register", address): REGISTRATIONS_PER_ADDRESS})
    password_hash = await asyncio.get_running_loop().run_in_executor(_hashing, _hasher.hash, password)
    async with pool.acquire() as conn, conn.transaction():
        if invitation is not None:  # first, so that a stranger cannot find out which addresses play here
            number = await conn.fetchval(
                """SELECT id FROM invitations WHERE code_hash = $1 AND used_by IS NULL AND revoked_at IS NULL
                   FOR UPDATE""",
                _digest("invitation", _typed(invitation)),
            )
            if number is None:
                raise RuleError("FORBIDDEN", "This invitation code is not valid or was already used.")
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
        if invitation is not None:
            await conn.execute(
                "UPDATE invitations SET used_by = $2, used_at = now() WHERE id = $1", number, user_id
            )
        return await _open_session(conn, user_id)


async def sign_in(pool, email: str, password: str, address: str, digits: str = "") -> str:
    """`digits` come from the authenticator app; only administrators need them."""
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
    user = await pool.fetchrow(
        "SELECT id, email, password_hash, role, second_secret FROM users WHERE email = $1", email
    )
    # An unknown email takes as long as a wrong password, so timing does not show who has an account.
    good = await _verify(user["password_hash"] if user else _unknown_user, password)
    if not user or not good:
        raise RuleError("AUTHENTICATION_REQUIRED", "The email address or password is wrong.")
    if user["role"] == "admin":
        await _second_step(pool, user, digits)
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
        return await _open_session(
            conn, user["id"], ADMIN_SESSION_LIFE if user["role"] == "admin" else SESSION_LIFE
        )


async def _second_step(pool, user, digits: str) -> None:
    if not digits:
        raise RuleError("SECOND_STEP_REQUIRED", "Please enter the six digits from your authenticator app.")
    await _count_attempt(pool, {_digest("second", user["email"]): CODE_FAILURES})
    step = second_step.matching_step(user["second_secret"], digits)
    if step is None or not await pool.fetchval(
        "UPDATE users SET second_used = $2 WHERE id = $1 AND second_used < $2 RETURNING true",
        user["id"],
        step,
    ):
        raise RuleError("AUTHENTICATION_REQUIRED", "The six digits are wrong or were already used.")
    await pool.execute("DELETE FROM attempts WHERE key = $1", _digest("second", user["email"]))


async def _make_code(conn, user_id: UUID, purpose: str) -> str:
    code = new_code(8)
    await conn.execute(
        """INSERT INTO email_codes VALUES ($1, $2, $3, now() + $4::interval)
           ON CONFLICT (user_id, purpose) DO UPDATE SET code_hash = $3, expires_at = now() + $4::interval""",
        user_id,
        purpose,
        _digest(purpose, str(user_id), _typed(code)),
        CODE_LIFE,
    )
    return code


async def _use_code(conn, user_id: UUID, purpose: str, code: str) -> bool:
    return bool(
        await conn.fetchval(
            """DELETE FROM email_codes WHERE user_id = $1 AND purpose = $2 AND code_hash = $3
               AND expires_at > now() RETURNING true""",
            user_id,
            purpose,
            _digest(purpose, str(user_id), _typed(code)),
        )
    )


async def confirmation(pool, user: User) -> str | None:
    """A code to send to the player's address, or None if it is confirmed already."""
    if user.confirmed:
        return None
    await _count_attempt(pool, {_digest("mail", user.email): CODES_PER_PERSON})
    return await _make_code(pool, user.id, "confirm")


async def confirm(pool, user: User, code: str) -> None:
    if user.confirmed:
        return
    await _count_attempt(pool, {_digest("confirm", user.email): CODE_FAILURES})
    async with pool.acquire() as conn, conn.transaction():
        if not await _use_code(conn, user.id, "confirm", code):
            raise RuleError("INVALID_REQUEST", "That code is wrong or too old.")
        await conn.execute("UPDATE users SET email_confirmed_at = now() WHERE id = $1", user.id)


async def recovery(pool, email: str, address: str) -> tuple[str, str] | None:
    """The address and a code to send there. None, which the caller keeps to itself, if nobody has it."""
    email = clean_email(email)
    await _count_attempt(
        pool, {_digest("mail", email): CODES_PER_PERSON, _digest("recover", address): CODES_PER_ADDRESS}
    )
    user_id = await pool.fetchval("SELECT id FROM users WHERE email = $1 AND deleted_at IS NULL", email)
    return user_id and (email, await _make_code(pool, user_id, "recover"))


async def reset(pool, email: str, code: str, password: str, address: str) -> None:
    """Choose a new password with a code. Every session ends, and an administrator still needs the digits."""
    email = clean_email(email)
    await _count_attempt(
        pool,
        {
            _digest("reset", email, address): CODE_FAILURES,
            _digest("reset", email): FAILURES_PER_ADDRESS,
            _digest("resets", address): FAILURES_PER_ADDRESS,
        },
    )
    password_hash = await asyncio.get_running_loop().run_in_executor(_hashing, _hasher.hash, password)
    async with pool.acquire() as conn, conn.transaction():
        user_id = await conn.fetchval("SELECT id FROM users WHERE email = $1 AND deleted_at IS NULL", email)
        if user_id is None or not await _use_code(conn, user_id, "recover", code):
            raise RuleError("INVALID_REQUEST", "That code is wrong or too old.")
        await conn.execute(
            """UPDATE users SET password_hash = $2, email_confirmed_at = coalesce(email_confirmed_at, now())
               WHERE id = $1""",
            user_id,
            password_hash,
        )
        await _end_sessions(conn, user_id)
        await conn.execute("DELETE FROM email_codes WHERE user_id = $1", user_id)


async def _end_sessions(conn, user_id: UUID) -> None:
    await conn.execute(
        "UPDATE sessions SET revoked_at = now() WHERE user_id = $1 AND revoked_at IS NULL", user_id
    )


async def user_of(pool, token: str) -> User:
    row = await pool.fetchrow(
        """SELECT u.id, u.email, u.name, s.id AS session, u.role,
                  u.email_confirmed_at IS NOT NULL AS confirmed, u.suspended_until
           FROM sessions s JOIN users u ON u.id = s.user_id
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


# --- what a player can do with their own data (V3-034)


async def own_data(conn, user: User) -> dict:
    """Everything stored about a player, except hashes and codes, which would only help a thief."""

    async def rows(sql: str) -> list[dict]:
        return [dict(r) for r in await conn.fetch(sql, user.id)]

    return {
        "account": (
            await rows(
                """SELECT id, email, name, role, created_at, email_confirmed_at, practiced_at
                   FROM users WHERE id = $1"""
            )
        )[0],
        "sign_ins": await rows(
            "SELECT created_at, expires_at, revoked_at FROM sessions WHERE user_id = $1 ORDER BY created_at"
        ),
        "invitations": await rows("SELECT note, used_at FROM invitations WHERE used_by = $1"),
        "countries": await rows(
            """SELECT p.name AS planet, c.country_name, c.capital_name, c.flag::text, c.focus, c.claimed_at
               FROM charters c JOIN planets p ON p.id = c.planet_id WHERE c.owner_id = $1"""
        ),
        "reports_sent": await rows("SELECT at, what, name, reason, note FROM reports WHERE reporter = $1"),
        "decided_about_you": await rows(
            """SELECT d.at, d.kind, d.what, d.before, d.after, d.reason, a.text AS appeal, a.answer
               FROM decisions d LEFT JOIN appeals a ON a.decision = d.id WHERE d.about = $1 ORDER BY d.id"""
        ),
        "decisions": await rows(
            """SELECT at, minute, command, args::text, result::text FROM country_commands
               WHERE user_id = $1 ORDER BY at"""
        ),
    }


async def delete(pool, user: User, password: str) -> None:
    """Remove the person from the account. The country and its money records stay, without a name."""
    from app.services import moderation, practice  # which themselves need this module

    if user.role == "admin":
        raise RuleError("FORBIDDEN", "Give up the administrator role before you delete this account.")
    await _count_attempt(pool, {_digest("delete", str(user.id)): CODE_FAILURES})
    if not await _verify(
        await pool.fetchval("SELECT password_hash FROM users WHERE id = $1", user.id), password
    ):
        raise RuleError("INVALID_REQUEST", "The password is wrong.")
    async with pool.acquire() as conn:
        await practice.leave(conn, user.id)
        async with conn.transaction():
            await conn.execute(
                """UPDATE users SET email = 'deleted-' || id || '@invalid',
                          name = 'Former player ' || left(id::text, 8), password_hash = '',
                          email_confirmed_at = NULL, deleted_at = now() WHERE id = $1""",
                user.id,
            )
            await conn.execute("UPDATE invitations SET note = '' WHERE used_by = $1", user.id)
            await moderation.forget(conn, user.id)
            await conn.execute("DELETE FROM email_codes WHERE user_id = $1", user.id)
            await conn.execute("DELETE FROM sessions WHERE user_id = $1", user.id)


# --- for the person who runs the server; used by admin.py


async def invite(conn, count: int, note: str) -> list[str]:
    codes = [new_code(12) for _ in range(count)]
    await conn.executemany(
        "INSERT INTO invitations (code_hash, note) VALUES ($1, $2)",
        [(_digest("invitation", _typed(c)), note) for c in codes],
    )
    return codes


async def invitations(conn) -> list[str]:
    rows = await conn.fetch(
        "SELECT i.*, u.name FROM invitations i LEFT JOIN users u ON u.id = i.used_by ORDER BY i.id"
    )
    return [
        f"{r['id']}  {r['note'] or '-'}: "
        + (f"used by {r['name']}" if r["used_by"] else "withdrawn" if r["revoked_at"] else "not used yet")
        for r in rows
    ]


async def withdraw_invitation(conn, number: int) -> None:
    if not await conn.fetchval(
        "UPDATE invitations SET revoked_at = now() WHERE id = $1 AND used_by IS NULL RETURNING true", number
    ):
        raise RuleError("NOT_FOUND", "There is no unused invitation with that number.")


async def _id_of(conn, email: str) -> UUID:
    found = await conn.fetchval("SELECT id FROM users WHERE email = $1", clean_email(email))
    if found is None:
        raise RuleError("NOT_FOUND", "Nobody has an account with that email address.")
    return found


async def recovery_code(conn, email: str) -> str:
    """For a player who cannot get the email. Give it only to somebody you know to be that player."""
    return await _make_code(conn, await _id_of(conn, email), "recover")


async def make_admin(conn, email: str) -> str:
    """Returns the secret for the authenticator app. Doing it again replaces a lost one."""
    secret = second_step.new_secret()
    async with conn.transaction():
        user_id = await _id_of(conn, email)
        await conn.execute(
            "UPDATE users SET role = 'admin', second_secret = $2, second_used = 0 WHERE id = $1",
            user_id,
            secret,
        )
        await _end_sessions(conn, user_id)
    return secret


async def remove_admin(conn, email: str) -> None:
    async with conn.transaction():
        user_id = await _id_of(conn, email)
        await conn.execute("UPDATE users SET role = 'player', second_secret = NULL WHERE id = $1", user_id)
        await _end_sessions(conn, user_id)
