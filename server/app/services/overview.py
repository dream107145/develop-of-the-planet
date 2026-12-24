"""How the planets are doing, for the person who runs them. Holds totals, never a player's email address."""

import json
from datetime import UTC, datetime
from statistics import median

from app.content import load_catalog
from app.domain.rules import DAY, HOUR, LOT, PPM, C
from app.repositories import planets
from app.services.planet_time import moment_of

SHOW_DAYS = 90
NEEDS = ("food", "water", "power", "shelter")
ENOUGH = 900_000  # the share of a need that counts as supplied, as in the balance lab


def solvent(r) -> bool:
    """As in the balance lab: no default, and both purses can meet the next day's costs."""
    return r["defaults"] == 0 and r["gov"] >= r["gov_cost"] and r["firm"] >= r["firm_cost"]


def supplied(r) -> bool:
    return all(r[k] >= ENOUGH for k in NEEDS)


def _group(rows: list) -> dict | None:
    if not rows:
        return None
    scores = [r["score"] for r in rows if r["score"] is not None]
    return {
        "countries": len(rows),
        "solvent": round(100 * sum(map(solvent, rows)) / len(rows), 1),
        "supplied": round(100 * sum(map(supplied, rows)) / len(rows), 1),
        "welfare": round(median(r["welfare"] for r in rows) / 10_000, 1),
        "score": round(median(scores) / 10_000, 1) if scores else None,
        "money": round(median(r["gov"] + r["firm"] for r in rows) / C),
    }


async def _planet(conn, p, now: datetime) -> dict:
    pid, today = p["id"], p["minute"] // DAY
    lands = {
        planets.country_id(r["slot"]): r
        for r in await conn.fetch(
            "SELECT slot, country_name, computer, owner_id FROM charters WHERE planet_id = $1", pid
        )
    }
    days: dict[int, dict[str, list]] = {}
    last: dict[str, dict] = {}
    for r in await conn.fetch(
        "SELECT * FROM country_days WHERE planet_id = $1 AND day > $2 ORDER BY day", pid, today - SHOW_DAYS
    ):
        group = "computers" if lands[r["country_id"]]["computer"] else "players"
        days.setdefault(r["day"], {"players": [], "computers": []})[group].append(r)
        last[r["country_id"]] = r
    traded = {
        r["day"]: r["lots"]
        for r in await conn.fetch(
            """SELECT (minute - 1) / 1440 + 1 AS day, sum(qty) / $3::bigint AS lots FROM trades
               WHERE planet_id = $1 AND minute > $2 GROUP BY 1""",
            pid,
            (today - SHOW_DAYS) * DAY,
            LOT,
        )
    }
    active = await conn.fetchrow(
        """SELECT count(DISTINCT k.user_id) FILTER (WHERE k.at > $2::timestamptz - interval '1 day') AS day,
                  count(DISTINCT k.user_id) AS week
           FROM country_commands k JOIN charters c ON c.id = k.charter_id
           WHERE c.planet_id = $1 AND k.at > $2::timestamptz - interval '7 days'""",
        pid,
        now,
    )
    money = await conn.fetch(
        """SELECT CASE WHEN name ~ ':(gov|firm|home)$' AND name !~ '^charter' THEN split_part(name, ':', 2)
                       WHEN name LIKE 'charter%' THEN 'free' ELSE 'other' END AS who,
                  sum(balance)::bigint AS total
           FROM accounts WHERE planet_id = $1 AND name <> 'genesis' GROUP BY 1""",
        pid,
    )
    return {
        "name": p["name"],
        "day": today + 1,
        "hour": p["minute"] % DAY // HOUR,
        "speed": p["speed"],
        "minutes_late": max(0, round((now - moment_of(p, p["minute"] + HOUR)).total_seconds() / 60)),
        "countries": {
            "players": sum(r["owner_id"] is not None for r in lands.values()),
            "computers": sum(r["computer"] for r in lands.values()),
            "free": sum(r["country_name"] is None for r in lands.values()),
        },
        "active_players": dict(active),
        "money": {r["who"]: r["total"] // C for r in money},
        "days": [
            {"day": day, "lots": int(traded.get(day, 0)), **{k: _group(v) for k, v in groups.items()}}
            for day, groups in sorted(days.items())
        ],
        "prices": await _prices(conn, pid, p["minute"]),
        "trouble": [
            {"country": lands[cid]["country_name"], "computer": lands[cid]["computer"], "why": why}
            for cid, r in sorted(last.items())
            if (why := _trouble(r))
        ],
    }


def _trouble(r) -> list[str]:
    short = [f"{k} {r[k] * 100 // PPM}%" for k in NEEDS if r[k] < ENOUGH]
    return [
        *(["cannot pay the next day"] if not solvent(r) and not r["defaults"] else []),
        *([f"{r['defaults']} unpaid bills"] if r["defaults"] else []),
        *(["short of " + ", ".join(short)] if short else []),
    ]


async def _prices(conn, pid, minute: int) -> list[dict]:
    """What a good costs inside the countries, compared with its reference price."""
    normal = {k: r.price for k, r in load_catalog().resources.items()}
    lots = {
        r["res"]: int(r["lots"])
        for r in await conn.fetch(
            """SELECT res, sum(qty) / $3::bigint AS lots FROM trades
               WHERE planet_id = $1 AND minute > $2 GROUP BY res""",
            pid,
            minute - 7 * DAY,
            LOT,
        )
    }
    rows = await conn.fetch(
        """SELECT resource, min(price) AS low, max(price) AS high,
                  percentile_disc(0.5) WITHIN GROUP (ORDER BY price) AS middle
           FROM country_prices WHERE planet_id = $1 GROUP BY resource ORDER BY resource""",
        pid,
    )
    return [
        {
            "good": r["resource"],
            **{k: round(100 * r[k] / normal[r["resource"]]) for k in ("low", "middle", "high")},
            "lots_week": lots.get(r["resource"], 0),
        }
        for r in rows
    ]


async def overview(conn, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    async with conn.transaction(isolation="repeatable_read", readonly=True):
        seen = await conn.fetchrow("SELECT * FROM watch")
        rows = await conn.fetch("SELECT * FROM planets WHERE practice_user IS NULL ORDER BY started_at")
        waits = await conn.fetchrow(
            """SELECT (SELECT count(*) FROM reports WHERE decision IS NULL) AS reports,
                      (SELECT count(*) FROM appeals WHERE accepted IS NULL) AS appeals,
                      (SELECT count(*) FROM reviews WHERE status = 'open') AS trades"""
        )
        return {
            "now": now.isoformat(),
            "watch": seen
            and {
                "at": seen["at"].isoformat(),
                "running": fresh(seen["at"], now),
                "problems": json.loads(seen["problems"]),
                "facts": json.loads(seen["facts"]),
            },
            "waiting": dict(waits),
            "planets": [await _planet(conn, p, now) for p in rows],
        }


def fresh(at: datetime, now: datetime) -> bool:
    return (now - at).total_seconds() < 300


async def all_well(conn, now: datetime | None = None) -> bool:
    """For a check from outside: the watcher runs, and nothing is broken."""
    seen = await conn.fetchrow("SELECT at, problems FROM watch")
    if seen is None or not fresh(seen["at"], now or datetime.now(UTC)):
        return False
    return not set(json.loads(seen["problems"])) - {"waiting"}
