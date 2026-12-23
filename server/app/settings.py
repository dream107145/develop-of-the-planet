"""Settings from environment variables, falling back to the git-ignored .env file."""

import os
from dataclasses import dataclass, field
from pathlib import Path

ENV_FILE = Path(__file__).parents[2] / ".env"


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)  # holds a password: keep it out of logs


def load_settings(env_file: Path = ENV_FILE) -> Settings:
    values = {}
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, eq, value = line.partition("=")
            if eq and not key.lstrip().startswith("#"):
                values[key.strip()] = value.strip()
    url = os.environ.get("DATABASE_URL") or values.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set. Run: python scripts/setup_dev_db.py")
    return Settings(url)
