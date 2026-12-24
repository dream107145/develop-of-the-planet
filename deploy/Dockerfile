# The game server, the planet clock, the backups and the watcher: one image, four commands (see compose.yml).
FROM python:3.11-slim-trixie

# The PostgreSQL programs must be as new as the server they back up.
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-common ca-certificates rsync openssh-client \
    && /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y \
    && apt-get install -y --no-install-recommends postgresql-client-18 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /game
COPY pyproject.toml .
RUN python -c "import tomllib; print(*tomllib.load(open('pyproject.toml', 'rb'))['project']['dependencies'], sep='\n')" \
        > /tmp/needed.txt \
    && pip install --no-cache-dir -r /tmp/needed.txt
COPY migrations migrations
COPY design design
COPY server/app server/app

RUN useradd --uid 1000 --create-home game && mkdir /backups && chown game /backups
USER game
ENV PYTHONPATH=/game/server PYTHONUNBUFFERED=1
CMD ["python", "-m", "uvicorn", "--factory", "app.api.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
