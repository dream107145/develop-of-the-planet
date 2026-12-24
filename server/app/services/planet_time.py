"""Between real time and planet time. Works on any row with `started_at` and `speed`."""

from datetime import datetime, timedelta


def minute_at(planet, now: datetime) -> float:
    """The planet minute that belongs to a real moment."""
    return (now - planet["started_at"]).total_seconds() / 60 * planet["speed"]


def moment_of(planet, minute: int) -> datetime:
    """The real moment at which a planet minute comes."""
    return planet["started_at"] + timedelta(minutes=minute / planet["speed"])


async def set_speed(conn, speed: int) -> list[str]:
    """Let planets run `speed` times as fast as real time, from their last finished hour on.

    Hours that were missed until now are skipped, not made up for. Practice planets have no clock.
    """
    rows = await conn.fetch(
        """UPDATE planets SET speed = $1::int,
                  started_at = now() - make_interval(secs => minute * 60.0 / $1::int)
           WHERE practice_user IS NULL RETURNING name""",
        speed,
    )
    return sorted(r["name"] for r in rows)
