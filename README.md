# Develop of the Planet

A persistent multiplayer strategy game about running a country. The project is in Stage 0: a headless economy engine, with no playable client yet.

- [Development plan](docs/DEVELOPMENT_PLAN.md)
- [Stage 0 assumptions](docs/STAGE0_ASSUMPTIONS.md)
- [Stage 0 report](docs/STAGE0_REPORT.md)
- [Design specs](design/Develop_of_the_Planet_Docs_V3/README.md), the source of truth

## Run it

Requires Python 3.11.

```
python -m pip install pytest hypothesis ruff
python -m pytest
python -m ruff check .
```

Balance experiments, with `server` on the Python path:

```
PYTHONPATH=server python -m simulation_lab.experiments --seeds 30 --workers 16     # bash
$env:PYTHONPATH="server"; python -m simulation_lab.experiments --seeds 30          # PowerShell
```
