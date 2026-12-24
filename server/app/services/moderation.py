"""Reports about names, decisions by the owner, and appeals (V3-033).

Names are the only words that players can show to each other. Nothing here happens by itself: a report waits
until the owner decides with a command of admin.py. Every decision is recorded with its reason, is shown to
the player, can be appealed once, and can be undone.
"""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import asyncpg

from app.content import load_catalog
from app.domain import autopilot
from app.domain.errors import RuleError
from app.domain.rules import DAY
from app.repositories.planet_store import PlanetStore
from app.repositories.planets import country_id
from app.services.accounts import clean_name

REPORTS_PER_DAY = 10
LONGEST_NOTE, LONGEST_APPEAL = 300, 1000
WHAT = {"country": "the country's name", "capital": "the capital's name", "player": "the president's name"}
REASONS = {
    "offensive": "insulting or hateful",
    "impersonation": "pretends to be somebody else",
    "personal": "shows personal data",
    "other": "something else",
}
NAMES = {"country": "country_name", "capital": "capital_name", "player": "player"}


# --- players


async def report(conn, user_id: UUID, planet_id: UUID, slot: int, what: str, reason: str, note: str) -> None:
    async with conn.transaction():
        await conn.execute("SELECT FROM users WHERE id = $1 FOR UPDATE", user_id)  # one at a time
        land = await _land(
            conn, "c.planet_id = $1 AND c.slot = $2 AND p.practice_user IS NULL", planet_id, slot
        )
        if land is None or land["owner_id"] is None:
            raise RuleError("NOT_FOUND", "No player leads this country.")
        if land["owner_id"] == user_id:
            raise RuleError("RULE_FORBIDDEN", "This is your own country.")
        if (
            await conn.fetchval(
                "SELECT count(*) FROM reports WHERE reporter = $1 AND at > now() - interval '1 day'", user_id
            )
            >= REPORTS_PER_DAY
        ):
            raise RuleError("RATE_LIMITED", f"You can send {REPORTS_PER_DAY} reports a day.")
        try:
            await conn.execute(
                """INSERT INTO reports (reporter, about, charter_id, what, name, reason, note)
                   VALUES ($1, $2, $3, $4, $5, $6, $7)""",
                user_id,
                land["owner_id"],
                land["id"],
                what,
                land[NAMES[what]],
                reason,
                _one_line(note),
            )
        except asyncpg.UniqueViolationError:
            raise RuleError("CONFLICT", "You have already reported this. A person will look at it.") from None


async def _land(conn, where: str, *args):
    return await conn.fetchrow(
        f"""SELECT c.id, c.planet_id, c.slot, c.owner_id, c.land_name, c.country_name, c.capital_name,
                   u.name AS player
            FROM charters c JOIN planets p ON p.id = c.planet_id LEFT JOIN users u ON u.id = c.owner_id
            WHERE {where} FOR UPDATE OF c""",
        *args,
    )


def _one_line(text: str) -> str:
    """The owner reads this in a terminal, so nothing in it may move the cursor or change colors."""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def suspension(until: datetime | None) -> str | None:
    """A sentence about a suspension that is still running."""
    endless = until is not None and until.year == 9999  # this is how "infinity" arrives, without a time zone
    if until is None or not endless and until <= datetime.now(UTC):
        return None
    end = "" if endless else f" until {until.astimezone(UTC):%d %B %Y, %H:%M} UTC"
    return f"This account is suspended{end}. Your country is safe and stays on its autopilot."


async def about(conn, user_id: UUID) -> list[dict]:
    """The decisions that a player should know about, newest first."""
    rows = await conn.fetch(
        """SELECT d.*, u.at AS undone_at, a.at AS appealed_at, a.text, a.accepted, a.answer
           FROM decisions d LEFT JOIN decisions u ON u.undoes = d.id LEFT JOIN appeals a ON a.decision = d.id
           WHERE d.about = $1 AND d.kind IN ('rename', 'suspend') ORDER BY d.id DESC""",
        user_id,
    )
    return [
        {
            "id": r["id"],
            "at": r["at"],
            "text": _told(r),
            "reason": r["reason"],
            "undone": r["undone_at"] is not None,
            "appeal": r["appealed_at"]
            and {"text": r["text"], "accepted": r["accepted"], "answer": r["answer"]},
        }
        for r in rows
    ]


def _told(r) -> str:
    if r["kind"] == "rename":
        return f"{WHAT[r['what']].capitalize()} was changed from “{r['before']}” to “{r['after']}”."
    if r["after"] == "infinity":
        return "Your account was suspended until further notice."
    return f"Your account was suspended until {datetime.fromisoformat(r['after']):%d %B %Y, %H:%M} UTC."


async def appeal(conn, user_id: UUID, decision: int, text: str) -> None:
    text = _one_line(text)
    if not text:
        raise RuleError("INVALID_REQUEST", "Please say why the decision is wrong.")
    async with conn.transaction():
        found = await conn.fetchrow(
            """SELECT EXISTS (SELECT FROM decisions u WHERE u.undoes = d.id) AS undone FROM decisions d
               WHERE id = $1 AND about = $2 AND kind IN ('rename', 'suspend')""",
            decision,
            user_id,
        )
        if found is None:
            raise RuleError("NOT_FOUND", "There is no such decision about you.")
        if found["undone"]:
            raise RuleError("CONFLICT", "This decision has already been undone.")
        try:
            await conn.execute("INSERT INTO appeals (decision, text) VALUES ($1, $2)", decision, text)
        except asyncpg.UniqueViolationError:
            raise RuleError("CONFLICT", "You have already appealed against this decision.") from None


async def forget(conn, user_id: UUID) -> None:
    """Part of deleting an account: old names and the person's own words go, the fact of a decision stays."""
    await conn.execute("UPDATE decisions SET before = NULL, after = NULL WHERE about = $1", user_id)
    await conn.execute("UPDATE reports SET name = NULL WHERE about = $1", user_id)
    await conn.execute("UPDATE reports SET note = '' WHERE reporter = $1", user_id)
    await conn.execute(
        "UPDATE appeals SET text = '' WHERE decision IN (SELECT id FROM decisions WHERE about = $1)", user_id
    )


# --- the owner


async def waiting(conn, everything: bool = False) -> dict[str, list[dict]]:
    reports = await conn.fetch(
        """SELECT r.id, r.at, r.what, r.name, r.reason, r.note, r.decision, p.name AS planet, c.slot,
                  c.country_name, u.name AS player, w.name AS reporter,
                  (SELECT count(*) FROM decisions d
                   WHERE d.about = r.about AND d.kind IN ('rename', 'suspend')
                   AND NOT EXISTS (SELECT FROM decisions x WHERE x.undoes = d.id)) AS earlier
           FROM reports r JOIN charters c ON c.id = r.charter_id JOIN planets p ON p.id = c.planet_id
           JOIN users u ON u.id = r.about JOIN users w ON w.id = r.reporter
           WHERE r.decision IS NULL OR $1 ORDER BY r.id""",
        everything,
    )
    appeals = await conn.fetch(
        """SELECT a.*, d.kind, d.what, d.before, d.after, d.reason, u.name AS player
           FROM appeals a JOIN decisions d ON d.id = a.decision JOIN users u ON u.id = d.about
           WHERE a.accepted IS NULL OR $1 ORDER BY a.decision""",
        everything,
    )
    decisions = await conn.fetch(
        """SELECT d.*, u.name AS player FROM decisions d JOIN users u ON u.id = d.about
           WHERE $1 ORDER BY d.id""",
        everything,
    )
    return {
        "reports": [dict(r) for r in reports],
        "appeals": [dict(r) for r in appeals],
        "decisions": [dict(r) for r in decisions],
    }


def in_words(found: dict[str, list[dict]]) -> list[str]:
    out = []
    for r in found["reports"]:
        state = f"decision {r['decision']}" if r["decision"] else "waits for you"
        out.append(
            f"Report {r['id']} ({state}): {WHAT[r['what']]} “{r['name'] or 'deleted'}”, "
            f"{REASONS[r['reason']]}. "
            f"{r['planet']}, country {r['slot']} “{r['country_name']}” of {r['player']}. "
            f"Reported by {r['reporter']}. Earlier decisions against this player: {r['earlier']}."
        )
        if r["note"]:
            out.append(f"    “{r['note']}”")
    for a in found["appeals"]:
        state = "waits for you" if a["accepted"] is None else "accepted" if a["accepted"] else "refused"
        change = f"“{a['before']}” became “{a['after']}”" if a["kind"] == "rename" else "suspended"
        out.append(
            f"Appeal against decision {a['decision']} ({state}): {a['player']}, {change}, {a['reason']}"
        )
        out.append(f"    “{a['text']}”")
    for d in found["decisions"]:
        more = f" of decision {d['undoes']}" if d["undoes"] else ""
        change = f", “{d['before']}” -> “{d['after']}”" if d["kind"] == "rename" else ""
        out.append(
            f"Decision {d['id']}, {d['at']:%Y-%m-%d %H:%M} by {d['decided_by']}: "
            f"{d['kind']}{more}, {d['player']}{change}. {d['reason']}"
        )
    return out


async def decide(
    conn,
    number: int,
    kind: str,
    reason: str,
    to: str | None = None,
    days: int | None = None,
    by: str = "owner",
) -> int:
    """`kind` is rename, suspend or dismiss. Returns the decision's number."""
    if not (reason := _one_line(reason)):
        raise RuleError("INVALID_REQUEST", "Please give a reason. The player will read it.")
    async with conn.transaction():
        r = await conn.fetchrow("SELECT * FROM reports WHERE id = $1 FOR UPDATE", number)
        if r is None or r["decision"]:
            raise RuleError("NOT_FOUND", "There is no waiting report with that number.")
        if (
            await conn.fetchval("SELECT deleted_at FROM users WHERE id = $1", r["about"])
            and kind == "suspend"
        ):
            raise RuleError("CONFLICT", "This player has deleted the account.")
        before = after = None
        if kind == "rename":
            land = await _land(conn, "c.id = $1", r["charter_id"])
            before = land[NAMES[r["what"]]]
            after = clean_name(to) if to else await _neutral(conn, land, r["what"])
            await _rename(conn, land, r["what"], after)
        elif kind == "suspend":
            before = await _suspended(conn, r["about"])
            until = datetime.now(UTC) + timedelta(days=days) if days else None
            after = until.isoformat() if until else "infinity"
            await _suspend(conn, r["about"], after)
        decision = await _record(
            conn, by, kind, r["about"], r["charter_id"], r["what"], before, after, reason
        )
        # The same name may have been reported by several people. A dismissal answers only this report.
        await conn.execute(
            """UPDATE reports SET decision = $1 WHERE decision IS NULL
               AND (id = $2 OR $3 AND charter_id = $4 AND what = $5)""",
            decision,
            number,
            kind != "dismiss",
            r["charter_id"],
            r["what"],
        )
    if kind == "suspend":
        await _start_autopilots(conn, r["about"], decision)
    return decision


async def _record(conn, by, kind, about, charter, what, before, after, reason, undoes=None) -> int:
    return await conn.fetchval(
        """INSERT INTO decisions (decided_by, kind, about, charter_id, what, before, after, reason, undoes)
           VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) RETURNING id""",
        *(by, kind, about, charter, what, before, after, reason, undoes),
    )


async def _neutral(conn, land, what: str) -> str:
    """A name that nobody else has: from the land, as countries of the computer get theirs."""
    if what == "capital":
        return f"{land['land_name']} City"
    if what == "player":
        return f"President {str(land['owner_id'])[:8]}"
    taken = await conn.fetchval(
        "SELECT count(*) FROM charters WHERE planet_id = $1 AND lower(country_name) = lower($2)",
        land["planet_id"],
        land["land_name"],
    )
    return f"New {land['land_name']}" if taken else land["land_name"]


async def _rename(conn, land, what: str, name: str) -> None:
    try:
        async with conn.transaction():
            if what == "player":
                await conn.execute("UPDATE users SET name = $2 WHERE id = $1", land["owner_id"], name)
            else:
                await conn.execute(f"UPDATE charters SET {NAMES[what]} = $2 WHERE id = $1", land["id"], name)
    except asyncpg.UniqueViolationError:
        raise RuleError("CONFLICT", f"Somebody else already has the name “{name}”.") from None
    news = json.dumps({"planet": str(land["planet_id"]), "everyone": True})
    await conn.execute("SELECT pg_notify('planet_changes', $1)", news)


async def _suspended(conn, user_id: UUID) -> str | None:
    """The end of a running suspension, as it is written in a decision."""
    until = await conn.fetchval("SELECT suspended_until FROM users WHERE id = $1 FOR UPDATE", user_id)
    if not suspension(until):
        return None
    return "infinity" if until.year == 9999 else until.isoformat()


async def _suspend(conn, user_id: UUID, until: str | None) -> None:
    await conn.execute(
        "UPDATE users SET suspended_until = $2::text::timestamptz WHERE id = $1", user_id, until
    )


async def _start_autopilots(conn, user_id: UUID, decision: int) -> None:
    """The country must not suffer: without an autopilot of the player's own it gets the suggested rules."""
    for land in await conn.fetch(
        """SELECT c.planet_id, c.slot FROM charters c JOIN planets p ON p.id = c.planet_id
           WHERE c.owner_id = $1 AND p.practice_user IS NULL""",
        user_id,
    ):
        async with conn.transaction():
            await conn.execute("SELECT FROM planets WHERE id = $1 FOR UPDATE", land["planet_id"])
            store = await PlanetStore.load(conn, land["planet_id"], load_catalog())
            w, cid = store.world, country_id(land["slot"])
            if not autopilot.settings(w.countries[cid])["until"]:
                rules = autopilot.suggest(w, w.countries[cid])
                more = {"rules": rules, "pause": True, "plan": [], "plan_cap": 0}
                w.submit(f"suspension-{decision}", cid, "autopilot", on=True, **more)
                await store.save(conn)


async def keep_autopilots(conn, store) -> None:
    """Called by the clock: the permission of a suspended player's autopilot does not run out."""
    w = store.world
    for r in await conn.fetch(
        """SELECT c.slot FROM charters c JOIN users u ON u.id = c.owner_id
           WHERE c.planet_id = $1 AND u.suspended_until > now()""",
        store.id,
    ):
        auto = w.countries[country_id(r["slot"])].autopilot
        if auto.get("until") and auto["until"] - w.minute <= DAY:
            auto["until"] = w.minute + w.rules.autopilot_days * DAY


async def undo(conn, number: int, reason: str, by: str = "owner") -> int:
    if not (reason := _one_line(reason)):
        raise RuleError("INVALID_REQUEST", "Please give a reason.")
    async with conn.transaction():
        d = await conn.fetchrow("SELECT * FROM decisions WHERE id = $1 FOR UPDATE", number)
        if d is None or d["kind"] == "undo":
            raise RuleError("NOT_FOUND", "There is no decision with that number that can be undone.")
        if await conn.fetchval("SELECT count(*) FROM decisions WHERE undoes = $1", number):
            raise RuleError("CONFLICT", "This decision has already been undone.")
        if d["kind"] == "rename":
            land = await _land(conn, "c.id = $1", d["charter_id"])
            if d["before"] is None or land[NAMES[d["what"]]] != d["after"]:
                raise RuleError("CONFLICT", "The name has changed again since then.")
            await _rename(conn, land, d["what"], d["before"])
        elif d["kind"] == "suspend":
            if await conn.fetchval(
                """SELECT count(*) FROM decisions d WHERE about = $1 AND kind = 'suspend' AND id > $2
                   AND NOT EXISTS (SELECT FROM decisions u WHERE u.undoes = d.id)""",
                d["about"],
                number,
            ):
                raise RuleError("CONFLICT", "Undo the newer suspension of this player first.")
            await _suspend(conn, d["about"], d["before"])
        else:
            await _reopen(conn, number)
        return await _record(
            conn, by, "undo", d["about"], d["charter_id"], d["what"], d["after"], d["before"], reason, number
        )


async def _reopen(conn, decision: int) -> None:
    try:
        async with conn.transaction():
            await conn.execute("UPDATE reports SET decision = NULL WHERE decision = $1", decision)
    except asyncpg.UniqueViolationError:
        raise RuleError("CONFLICT", "The same player has reported this again since then.") from None


async def answer(conn, decision: int, accept: bool, text: str, by: str = "owner") -> None:
    if not (text := _one_line(text)):
        raise RuleError("INVALID_REQUEST", "Please write an answer. The player will read it.")
    async with conn.transaction():
        if not await conn.fetchval(
            """UPDATE appeals SET accepted = $2, answer = $3, answered_at = now()
               WHERE decision = $1 AND accepted IS NULL RETURNING true""",
            decision,
            accept,
            text,
        ):
            raise RuleError("NOT_FOUND", "No appeal against that decision waits for you.")
        if accept and not await conn.fetchval("SELECT count(*) FROM decisions WHERE undoes = $1", decision):
            await undo(conn, decision, f"Appeal accepted: {text}", by)
