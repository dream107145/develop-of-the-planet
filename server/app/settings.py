"""Settings from environment variables, falling back to the git-ignored .env file."""

import os
from dataclasses import dataclass, field
from pathlib import Path

ENV_FILE = Path(__file__).parents[2] / ".env"
KEYS = ("DATABASE_URL", "INVITE_ONLY", "MAIL_URL", "MAIL_FROM")


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)  # holds a password: keep it out of logs
    invite_only: bool = False  # a new account needs a code from the owner and a checked email address
    mail_url: str = field(default="", repr=False)  # smtps://user:password@host:465
    mail_from: str = ""
    limits: bool = True  # stop floods of requests

    def __post_init__(self):
        if self.mail_url and not (self.mail_url.startswith(("smtps://", "smtp://")) and self.mail_from):
            raise SystemExit("MAIL_URL must start with smtps:// or smtp://, and MAIL_FROM must be set.")
        if self.invite_only and not self.mail_url:
            raise SystemExit("INVITE_ONLY needs MAIL_URL and MAIL_FROM: every email address is checked.")


def load_settings(env_file: Path = ENV_FILE) -> Settings:
    values = {}
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, eq, value = line.partition("=")
            if eq and not key.lstrip().startswith("#"):
                values[key.strip()] = value.strip()
    values |= {k: v for k in KEYS if (v := os.environ.get(k))}
    url = values.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set. Run: python scripts/setup_dev_db.py")
    closed = values.get("INVITE_ONLY", "0")
    if closed not in ("0", "1"):
        raise SystemExit("INVITE_ONLY must be 0 or 1.")
    return Settings(url, closed == "1", values.get("MAIL_URL", ""), values.get("MAIL_FROM", ""))
