"""The six digits of an authenticator app (RFC 6238), as the administrator's second sign-in step."""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

STEP = 30  # seconds


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def digits(secret: str, step: int) -> str:
    mac = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    at = mac[-1] & 15
    return f"{(struct.unpack('>I', mac[at : at + 4])[0] & 0x7FFFFFFF) % 1_000_000:06}"


def matching_step(secret: str, code: str, now: float | None = None) -> int | None:
    """The time step these digits belong to. A clock may be up to 30 seconds off."""
    here = int((time.time() if now is None else now) // STEP)
    code = code.replace(" ", "")
    good = [
        s
        for s in (here - 1, here, here + 1)
        if hmac.compare_digest(digits(secret, s).encode(), code.encode())
    ]
    return max(good, default=None)


def address(secret: str, email: str) -> str:
    """What an authenticator app reads from a QR code."""
    name = quote("Develop of the Planet")
    return f"otpauth://totp/{name}:{quote(email)}?secret={secret}&issuer={name}"
