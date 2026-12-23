"""National Development Index in points, from the game's own daily scores."""

from app.domain import score


def ndi(w, c) -> float:
    return (score.average(w.rules, c.history) or 0) / 10_000
