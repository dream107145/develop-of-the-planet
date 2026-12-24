"""Stops floods of requests before they reach the database.

Each address and each session has a bucket that empties with every request and fills again with time. The
buckets live in memory: the game has one server process, and after a restart everybody starts with a full one.
Sign-in has its own, stricter limits in services/accounts.py.
"""

import ipaddress
import time

from fastapi import Request

from app.domain.errors import RuleError

LARGEST = 64 * 1024  # bytes; the longest real request, an autopilot plan, has about 5,000
MOST_BUCKETS = 20_000


class Bucket:
    def __init__(self, size: int, per_second: float):
        self.size, self.per_second = size, per_second
        self.levels: dict[object, tuple[float, float]] = {}

    def take(self, key, now: float) -> bool:
        level, since = self.levels.get(key, (self.size, now))
        level = min(self.size, level + (now - since) * self.per_second)
        if len(self.levels) >= MOST_BUCKETS and key not in self.levels:
            self._forget_full(now)
        self.levels[key] = (level - 1 if level >= 1 else level), now
        return level >= 1

    def _forget_full(self, now: float) -> None:
        self.levels = {
            k: (v, t) for k, (v, t) in self.levels.items() if v + (now - t) * self.per_second < self.size
        }


class Limits:
    """Generous for people: the game reads three pages when an hour has passed, and rarely more."""

    def __init__(self):
        self.addresses = Bucket(400, 60)  # several players may share one address
        self.sessions = Bucket(80, 10)

    def check(self, request: Request) -> None:
        now = time.monotonic()
        session = request.headers.get("authorization")
        good = self.addresses.take(address_of(request), now)
        if good and session:
            good = self.sessions.take(hash(session), now)
        if not good:
            raise RuleError("RATE_LIMITED", "Too many requests. Please wait a moment.")


def check_size(request: Request) -> None:
    """The game always says how long a request is."""
    length = request.headers.get("content-length", "0")
    unknown = "transfer-encoding" in request.headers
    if unknown or not length.isdecimal() or int(length) > LARGEST:
        raise RuleError("TOO_LARGE", "The request is too long.")


def address_of(connection) -> str:
    """The direct connection only, because anyone can fake a forwarded address.

    Behind a proxy, uvicorn must be told which proxy to trust; it then puts the player's address here.
    """
    host = connection.client.host if connection.client else "unknown"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return host
    if ip.version == 6 and not ip.ipv4_mapped:  # one household owns a whole block of these
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return host
