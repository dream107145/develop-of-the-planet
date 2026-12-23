# Develop of the Planet

A persistent multiplayer strategy game about running a country. Stage 0 (the economy engine) is done and Stage 1 (server, map and login) has started. There is no playable client yet.

- [Development plan](docs/DEVELOPMENT_PLAN.md)
- [Stage 0 assumptions](docs/STAGE0_ASSUMPTIONS.md)
- [Stage 0 report](docs/STAGE0_REPORT.md)
- [Tested rule proposals](docs/STAGE0_PROPOSALS.md)
- [Stage 1 plan](docs/STAGE1_PLAN.md)
- [Design specs](design/Develop_of_the_Planet_Docs_V3/README.md), the source of truth

## Run it

Requires Python 3.11.

```
python -m pip install -e ".[dev]"
python -m pytest -n 6
python -m ruff check .
```

Database tests start their own temporary PostgreSQL and delete it afterwards. They need PostgreSQL installed, but not running, and never touch your databases.

### Server

Needs a running PostgreSQL. The first command creates a separate database and user, and asks for your PostgreSQL administrator password.

```
python scripts/setup_dev_db.py
python -m app.migrate
python -m uvicorn --factory app.api.main:create_app
```

Then open http://127.0.0.1:8000/api/v1/health.

### Balance experiments

With `server` on the Python path:

```
PYTHONPATH=server python -m simulation_lab.experiments --seeds 30 --workers 16     # bash
$env:PYTHONPATH="server"; python -m simulation_lab.experiments --seeds 30          # PowerShell
```
