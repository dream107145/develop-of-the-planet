#!/bin/bash
# Fills the empty database from a backup: deploy/restore.sh planet-20270131T120000Z.dump
# It refuses a database that already holds something. See docs/SERVER_GUIDE.md, section 6.
set -euo pipefail
cd "$(dirname "$0")"
file="${1:?Which backup? See: docker compose run --rm --no-deps backup python -m app.workers.backup list}"
# As the user of the game, who must own the restored tables, but with the folder of the backups.
docker compose run --rm -T --no-deps backup sh -c \
    'DATABASE_URL="$1" python -m app.workers.backup restore "$2"' sh \
    "postgresql://game:$(sed -n 's/^GAME_PASSWORD=//p' .env)@db:5432/planet" "$file"
