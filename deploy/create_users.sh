#!/bin/bash
# Runs once, when the database is created. "game" owns the planets. "keeper" makes the backups: it can read
# everything and create its own database for the restore drill, but it cannot change the game.
set -euo pipefail
: "${GAME_PASSWORD:?}" "${KEEPER_PASSWORD:?}"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname template1 <<'SQL'
\getenv game_password GAME_PASSWORD
\getenv keeper_password KEEPER_PASSWORD
CREATE EXTENSION IF NOT EXISTS postgis;  -- so that every new database has it; the two users may not add it
CREATE ROLE game LOGIN PASSWORD :'game_password';
CREATE ROLE keeper LOGIN CREATEDB PASSWORD :'keeper_password';
GRANT pg_read_all_data TO keeper;
\connect postgres
CREATE DATABASE planet OWNER game TEMPLATE template1;
REVOKE ALL ON DATABASE planet FROM PUBLIC;
GRANT CONNECT ON DATABASE planet TO keeper;
SQL
