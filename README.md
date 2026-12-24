# Develop of the Planet

A persistent multiplayer strategy game about running a country. Stage 0 (the economy engine), Stage 1 (server, map, login and first client), Stage 2 (running your country), Stage 3 (trade between countries) and Stage 4 (goals and competition) are built. You can found a country, build, found new towns anywhere on your land, tax, recover from shortages, trade on a planetary market, sign supply contracts, leave an autopilot in charge, and compare your country with others of its age. New players learn the basics on a private practice planet.

- [Development plan](docs/DEVELOPMENT_PLAN.md)
- [Stage 0 assumptions](docs/STAGE0_ASSUMPTIONS.md)
- [Stage 0 report](docs/STAGE0_REPORT.md)
- [Tested rule proposals](docs/STAGE0_PROPOSALS.md)
- [Stage 1 plan](docs/STAGE1_PLAN.md)
- [Stage 1 report](docs/STAGE1_REPORT.md)
- [Stage 2 plan](docs/STAGE2_PLAN.md)
- [Stage 2 report](docs/STAGE2_REPORT.md)
- [Stage 3 plan](docs/STAGE3_PLAN.md)
- [Stage 3 report](docs/STAGE3_REPORT.md)
- [Stage 4 plan](docs/STAGE4_PLAN.md)
- [Stage 4 report](docs/STAGE4_REPORT.md)
- [Stage 5 plan](docs/STAGE5_PLAN.md)
- [Server guide](docs/SERVER_GUIDE.md): set up, watch and restore the server of the alpha
- [Play tests with real people](docs/playtest/HOST_GUIDE.md)
- [Design specs](design/Develop_of_the_Planet_Docs_V3/README.md), the source of truth

## Run it

Requires Python 3.11, PostgreSQL 18 with PostGIS, and Godot 4.8.

```
python -m pip install -e ".[dev]"
python -m pytest -n 6
python -m ruff check .
```

Database tests start their own temporary PostgreSQL and delete it afterwards. They need PostgreSQL installed, but not running, and never touch your databases.

The client test plays a whole first visit in a real window. It only runs when `GODOT` names the Godot program:

```
$env:GODOT="C:\path\to\Godot_v4.8-stable_win64_console.exe"; python -m pytest server/tests/test_client.py
```

### Play

Set up once. The first command creates a separate database and user, and asks for your PostgreSQL administrator password.

```
python scripts/setup_dev_db.py
python -m app.migrate
python -m app.admin create-planet --name "Nova Terra" --seed 1
```

Then start the server, the real-time clock and the game window together:

```
python scripts/play.py
```

It first brings the database and existing planets up to date. A planet with fewer than eight active countries also gets computer-run ones, so that there is somebody to trade with. The game opens in its own window, not in a browser. The server at http://127.0.0.1:8765 only answers while this command runs.

More countries: `create-planet` takes `--slots 120 --computers 60` for a larger planet, and an existing planet gets more computer-run countries (at most half of its places) with

```
python -m app.admin add-computers --planet "Nova Terra" --total 24
```

This planet makes 60 hours in a real hour, and it waits while the game is closed. `python scripts/play.py --speed 1` gives real time. On a server that runs the clock by itself, the clock catches up on every missed hour after a break; `python -m app.admin set-speed` changes the speed of its planets.

### A server for invited players

Put these lines into the `.env` file of the server. Everybody then needs an invitation, and confirms the email address before playing.

```
INVITE_ONLY=1
MAIL_URL=smtps://user:password@mail.example.com:465
MAIL_FROM=game@example.com
```

Behind a proxy, start uvicorn with `--proxy-headers` and `--forwarded-allow-ips` set to the proxy's address. Otherwise all players share one request limit.

```
python -m app.admin create-planet --name "Alpha" --seed 5 --computers 24 --speed 4
python -m app.admin invite --count 5 --note "first group"     # each code makes one account
python -m app.admin invitations
python -m app.admin recovery-code EMAIL                       # for a player who cannot get the email
python -m app.admin make-admin EMAIL                          # signing in then also needs an authenticator app
```

`LOAD_TEST=1 python -m pytest -s server/tests/test_load.py` measures the speed with 48 countries and 24 players at once.

### Backups and warnings

The [server guide](docs/SERVER_GUIDE.md) starts all of this by itself. To back up the planet on this computer:

```
$env:PYTHONPATH="server"; $env:BACKUP_FOLDER="D:\planet-backups"; python -m app.workers.backup now
python -m app.workers.backup list
```

`now` also restores the new backup into a second database once a week. That needs a database user who may create databases; without one, the backup is still made and only this proof fails. `python -m app.workers.watch` checks the clock, the sums, the backups and the disk every minute. An administrator sees the result, and the health of the economy, at http://127.0.0.1:8765/owner.

### Reported names

Players can report the name of a country, a capital or a president. Nothing happens until you decide. The player reads your reason and can object once.

```
python -m app.admin reports                                   # what waits for you; --all shows everything
python -m app.admin report 3 rename --reason "Insulting"      # --to NAME chooses the new name
python -m app.admin report 3 suspend --days 7 --reason "..."  # the country stays on its autopilot
python -m app.admin report 3 dismiss --reason "A normal word"
python -m app.admin appeal 5 accept --reason "You are right"  # 5 is the number of the decision
python -m app.admin undo 5 --reason "A mistake"
```

### Unusual trades

The server records trades between two players that look arranged, and holds the contract points involved until you decide. It takes nothing away.

```
python -m app.admin reviews
python -m app.admin review CASE fine
python -m app.admin review CASE unfair
```

### Balance experiments

With `server` on the Python path:

```
PYTHONPATH=server python -m simulation_lab.experiments --seeds 30 --workers 16     # bash
$env:PYTHONPATH="server"; python -m simulation_lab.experiments --seeds 30          # PowerShell
```
