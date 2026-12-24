"""Backs up the database every ten minutes, and proves once a week that a backup can be restored.

    python -m app.workers.backup                 go on for ever, as on a server
    python -m app.workers.backup now             one backup
    python -m app.workers.backup list            what there is
    python -m app.workers.backup drill [FILE]    restore the newest one into a second database for a test
    python -m app.workers.backup restore FILE    fill the empty database of DATABASE_URL

BACKUP_FOLDER says where, and BACKUP_COPY_TO names a second place. The user in DATABASE_URL must be able to
read everything, and to create a database for the drill.
"""

import argparse
import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncpg

from app.services import backups
from app.services.backups import BackupError
from app.settings import Settings, load_settings

log = logging.getLogger("app.backup")
EVERY = 600  # seconds; at most 15 minutes of play may be lost
AGAIN = 60  # after a failure
DRILL_EVERY = timedelta(days=7)
DRILL_AGAIN = timedelta(hours=6)
EXPECTED = (BackupError, OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError)


def status_of(folder: Path) -> dict:
    """What the last rounds did. The watcher reads it."""
    try:
        return json.loads((folder / "status.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def note(folder: Path, **news) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    half = folder / "status.half"
    half.write_text(json.dumps(status_of(folder) | news, indent=1), encoding="utf-8")
    half.replace(folder / "status.json")


async def attempt(folder: Path, name: str, work) -> bool:
    """Do one thing and note how it went: `name` holds the last success, `name`_error the present problem."""
    try:
        done = await work
    except Exception as exc:  # whatever happened, the next backup must still be tried
        text = str(exc) if isinstance(exc, BackupError) else type(exc).__name__
        log.error("%s failed: %s", name, text, exc_info=not isinstance(exc, EXPECTED))
        note(folder, **{f"{name}_error": text, f"{name}_failed_at": datetime.now(UTC).isoformat()})
        return False
    log.info("%s done: %s", name, done)
    note(folder, **{name: {"at": datetime.now(UTC).isoformat(), "what": done}, f"{name}_error": None})
    return True


async def _backup(settings: Settings, folder: Path) -> str:
    file = await backups.make(settings.database_url, folder)
    backups.prune(folder)
    return file.name


async def _copy(settings: Settings, folder: Path) -> str:
    await asyncio.to_thread(backups.copy, folder, settings.backup_copy_to)
    return backups.finished(folder)[-1][1].name


def drill_is_due(status: dict, now: datetime) -> bool:
    if status.get("drill_error"):
        return now - datetime.fromisoformat(status["drill_failed_at"]) >= DRILL_AGAIN
    last = status.get("drill")
    return last is None or now - datetime.fromisoformat(last["at"]) >= DRILL_EVERY


async def round_(settings: Settings, folder: Path) -> bool:
    good = await attempt(folder, "backup", _backup(settings, folder))
    if settings.backup_copy_to and backups.finished(folder):
        good = await attempt(folder, "copy", _copy(settings, folder)) and good
    if good and drill_is_due(status_of(folder), datetime.now(UTC)):
        await attempt(folder, "drill", backups.drill(settings.database_url, backups.finished(folder)[-1][1]))
    return good


async def run(settings: Settings, folder: Path) -> None:
    loop = asyncio.get_running_loop()
    while True:
        began = loop.time()
        good = await round_(settings, folder)
        await asyncio.sleep(max(0, began + (EVERY if good else AGAIN) - loop.time()))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("what", nargs="?", default="run", choices=("run", "now", "list", "drill", "restore"))
    parser.add_argument("file", nargs="?", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    settings = load_settings()
    if not settings.backup_folder:
        raise SystemExit("BACKUP_FOLDER is not set.")
    folder = Path(settings.backup_folder)
    file = args.file and (args.file if args.file.exists() else folder / args.file)
    if file and not file.exists():
        raise SystemExit(f"There is no file {args.file}.")
    try:
        if args.what == "run":
            asyncio.run(run(settings, folder))
        elif args.what == "now":
            if not asyncio.run(round_(settings, folder)):
                raise SystemExit("Something failed. The messages above say what.")
        elif args.what == "list":
            for taken, found in backups.finished(folder):
                print(f"{taken:%Y-%m-%d %H:%M} UTC  {found.stat().st_size / 1e6:8.1f} MB  {found.name}")
        elif args.what == "drill":
            known = backups.finished(folder)
            if not file and not known:
                raise SystemExit("There is no backup yet.")
            if not asyncio.run(
                attempt(folder, "drill", backups.drill(settings.database_url, file or known[-1][1]))
            ):
                raise SystemExit("The drill failed. This backup must not be trusted.")
        else:
            if not file:
                raise SystemExit("Which backup? See: python -m app.workers.backup list")
            about = asyncio.run(backups.restore(settings.database_url, file))
            print(f"Restored the state of {about['taken_at']}. All rows and sums match.")
    except EXPECTED as exc:
        raise SystemExit(str(exc) or type(exc).__name__) from None
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
