"""Looks after the server once a minute and writes to the owner when something is wrong, or right again.

Run with: python -m app.workers.watch

It cannot report that the whole computer is gone. For that, a service outside asks /api/v1/watch, which is
only fine while this program runs and finds nothing.
"""

import asyncio
import json
import logging
import shutil
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncpg

from app.services import backups, mail, soundness
from app.services.planet_time import moment_of
from app.settings import Settings, load_settings
from app.workers.backup import status_of

log = logging.getLogger("app.watch")
EVERY = 60  # seconds
SUMS_EVERY = 600
LATE = timedelta(minutes=2)  # doc 12
OLDEST_BACKUP = timedelta(minutes=15)
FREE = 0.15  # of the disk
REMIND = timedelta(days=1)
TASK = "waiting"  # work for the owner, but nothing is broken


async def look_at_database(conn, now: datetime) -> dict[str, str]:
    out, late = {}, []
    for p in await conn.fetch(
        "SELECT name, minute, started_at, speed FROM planets WHERE practice_user IS NULL"
    ):
        behind = now - moment_of(p, p["minute"] + 60)
        if behind > LATE:
            late.append(f"{p['name']} is {round(behind.total_seconds() / 60)} minutes late")
    if late:
        out["clock"] = "The planet clock is late: " + "; ".join(late) + "."
    row = await conn.fetchrow(
        """SELECT (SELECT count(*) FROM reports WHERE decision IS NULL) AS reports,
                  (SELECT count(*) FROM appeals WHERE accepted IS NULL) AS appeals,
                  (SELECT count(*) FROM reviews WHERE status = 'open') AS trades"""
    )
    if any(row.values()):
        out[TASK] = (
            f"These wait for your decision: {row['reports']} reported names, {row['appeals']} appeals, "
            f"{row['trades']} unusual trades."
        )
    return out


def look_at_backups(settings: Settings, now: datetime) -> dict[str, str]:
    out, folder = {}, Path(settings.backup_folder)
    status, known = status_of(folder), backups.finished(folder)
    why = f" Last error: {status['backup_error']}" if status.get("backup_error") else ""
    if not known:
        out["backup"] = "There is no backup at all." + why
    elif now - known[-1][0] > OLDEST_BACKUP:
        out["backup"] = f"The newest backup is from {known[-1][0]:%Y-%m-%d %H:%M} UTC.{why}"
    if settings.backup_copy_to:
        last = status.get("copy")
        if last is None or now - datetime.fromisoformat(last["at"]) > OLDEST_BACKUP:
            when = f"since {last['at'][:16]} UTC" if last else "at all"
            why = f" Last error: {status['copy_error']}" if status.get("copy_error") else ""
            out["copy"] = f"No backup reached the second place {when}.{why}"
    if status.get("drill_error"):
        out["drill"] = f"The last restore drill failed: {status['drill_error']}"
    return out


def look_at_disk(folder: Path) -> dict[str, str]:
    disk = shutil.disk_usage(folder)
    if disk.free < FREE * disk.total:
        return {
            "disk": f"The disk is nearly full: {disk.free / 1e9:.1f} GB of {disk.total / 1e9:.0f} GB free."
        }
    return {}


def look_at_server(url: str) -> dict[str, str]:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/v1/health", timeout=10):
            return {}
    except urllib.error.HTTPError as exc:
        return {"server": f"The game server says that it cannot work (code {exc.code})."}
    except (OSError, ValueError):
        return {"server": "The game server does not answer."}


class Watcher:
    def __init__(self, settings: Settings, deliver=mail.deliver):
        self.settings, self.deliver = settings, deliver
        self.last: dict[str, str] = {}  # of the round before
        self.told: dict[str, datetime] = {}
        self.sums: dict[str, str] = {}
        self.sums_at = 0.0

    async def look(self, now: datetime) -> dict[str, str]:
        """Everything that is wrong now. Each part is looked at even if another one fails."""
        s, found = self.settings, {}
        try:
            conn = await asyncpg.connect(s.database_url, timeout=10)
        except (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
            found["database"] = f"The database does not answer ({type(exc).__name__})."
        else:
            try:
                found |= await self._part("clock", look_at_database(conn, now))
                if time.monotonic() - self.sums_at >= SUMS_EVERY or not self.sums_at:
                    self.sums = await self._part("sums", self._sums(conn))
                    self.sums_at = time.monotonic()
                found |= self.sums
            finally:
                conn.terminate()
        if s.backup_folder:
            found |= await self._part("backup", asyncio.to_thread(look_at_backups, s, now))
            found |= await self._part("disk", asyncio.to_thread(look_at_disk, Path(s.backup_folder)))
        if s.game_url:
            found |= await self._part("server", asyncio.to_thread(look_at_server, s.game_url))
        return found

    async def _part(self, kind: str, work) -> dict[str, str]:
        try:
            return await work
        except Exception as exc:  # not being able to look is a problem too
            log.exception("could not check: %s", kind)
            return {kind: f"The watcher could not check this ({type(exc).__name__})."}

    @staticmethod
    async def _sums(conn) -> dict[str, str]:
        wrong = await soundness.wrong(conn)
        return {"sums": "Money or goods do not add up: " + "; ".join(wrong)} if wrong else {}

    async def round_(self, now: datetime | None = None) -> dict[str, str]:
        now = now or datetime.now(UTC)
        found = await self.look(now)
        await self._keep(now, found)
        # Twice in a row, so that a restart does not make a warning.
        sure = {k: text for k, text in found.items() if k in self.last}
        self.last = found
        new = {k: text for k, text in sure.items() if k not in self.told or now - self.told[k] >= REMIND}
        over = [k for k in self.told if k not in found]
        if (new or over) and await self._tell(new, over, sure):
            self.told |= dict.fromkeys(new, now)
            for k in over:
                del self.told[k]
        return found

    async def _tell(self, new: dict[str, str], over: list[str], all_now: dict[str, str]) -> bool:
        """Returns whether the owner knows; if not, the next round tries again."""
        s = self.settings
        for text in new.values():
            log.warning(text)
        if over:
            log.info("fine again: %s", ", ".join(over))
        if not (s.mail_url and s.owner_email):
            return True  # the log is all there is
        lines = [*new.values(), *(f"Fine again: {k}." for k in over)]
        rest = [text for k, text in all_now.items() if k not in new]
        if rest:
            lines += ["Still open:", *rest]
        title = f"Problem: {', '.join(new)}" if set(new) - {TASK} else "Something waits for you"
        title = title if new else f"Fine again: {', '.join(over)}"
        text = "\n\n".join(lines) + "\n\nWhat to do is written in docs/SERVER_GUIDE.md, section 7.\n"
        return await asyncio.to_thread(
            self.deliver, s.mail_url, s.mail_from, s.owner_email, f"Develop of the Planet. {title}", text
        )

    async def _keep(self, now: datetime, found: dict[str, str]) -> None:
        """For the owner's page and for the check from outside."""
        facts = {}
        if self.settings.backup_folder:
            folder = Path(self.settings.backup_folder)
            known = backups.finished(folder)
            facts = {
                "backups": len(known),
                "newest_backup": known[-1][0].isoformat() if known else None,
                "drill": status_of(folder).get("drill"),
                "second_place": bool(self.settings.backup_copy_to),
            }
        try:
            conn = await asyncpg.connect(self.settings.database_url, timeout=10)
            try:
                await conn.execute(
                    """INSERT INTO watch (at, problems, facts) VALUES ($1, $2, $3)
                       ON CONFLICT (one) DO UPDATE SET (at, problems, facts) = ($1, $2, $3)""",
                    now,
                    json.dumps(found),
                    json.dumps(facts),
                )
            finally:
                conn.terminate()
        except (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
            log.warning("could not store the result (%s)", type(exc).__name__)


async def run(settings: Settings) -> None:
    watcher = Watcher(settings)
    while True:
        try:
            await watcher.round_()
        except Exception:  # the watcher must go on, whatever happened
            log.exception("this round failed")
        await asyncio.sleep(EVERY)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    asyncio.run(run(load_settings()))
