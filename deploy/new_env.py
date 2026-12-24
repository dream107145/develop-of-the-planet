"""Writes deploy/.env with new random passwords: python3 deploy/new_env.py

It never overwrites an existing file, because the database would no longer accept the new passwords.
"""

import os
import re
import secrets
from pathlib import Path

HERE = Path(__file__).parent


def main(folder: Path = HERE) -> None:
    target = folder / ".env"
    text = (HERE / "env.example").read_text(encoding="utf-8")
    text = re.sub(r"=NEW$", lambda _: f"={secrets.token_hex(24)}", text, flags=re.MULTILINE)
    try:
        handle = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # only for its owner
    except FileExistsError:
        raise SystemExit(f"{target} already exists. Nothing was changed.") from None
    with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    (folder / "keys").mkdir(exist_ok=True)
    print(f"Wrote {target}. Now fill in the first lines.")


if __name__ == "__main__":
    main()
