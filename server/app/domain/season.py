"""Age groups, places, seasons, and what a country is remembered for (doc 16 sections 2 and 3, decision U4).

Medals are history only. Nothing here touches money, goods or production.
"""

from . import review
from .rules import DAY, PPM
from .score import average, parts

DIVISIONS = ("Foundation", "Growth", "Established")
BOARDS = {  # special rankings, each the mean of the last seven days
    "overall": lambda d: d["score"],
    "economy": lambda d: d["gdp"],
    "trade": lambda d: d["handled"],
    "technology": lambda d: d["tech"] * PPM,
    "welfare": lambda d: d["welfare"],
    "environment": lambda d: d["environment"],
}


def division(rules, c, minute: int) -> int:
    age = (minute - c.activated) // DAY
    return sum(age >= days for days in rules.divisions)


def number(rules, minute: int) -> tuple[int, int]:
    """The running season and the days it still lasts."""
    day = minute // DAY
    return day // rules.season_days + 1, rules.season_days - day % rules.season_days


def _week(rules, c) -> list[dict]:
    return [d for d in c.history[-rules.score_days :] if d["score"] is not None]


def standing(w, c) -> dict:
    """One country's own numbers. Without seven whole days they are provisional and have no place."""
    r, days = w.rules, _week(w.rules, c)
    before = average(r, c.history[: -r.score_days])
    values = {k: sum(read(d) for d in days) // len(days) if days else None for k, read in BOARDS.items()}
    each = [parts(r, c.population, d) for d in days]
    return {
        "id": c.id,
        "division": division(r, c, w.minute),
        "eligible": not c.computer and len(days) >= r.score_days,
        "computer": bool(c.computer),
        "days": len(days),
        "values": values,
        "parts": {k: sum(p[k] for p in each) // len(each) for k in each[0]} if each else None,
        "change": values["overall"] - before if days and before is not None else None,
        "places": {},
    }


def table(w) -> list[dict]:
    """Every country with its place on each board of its age group. Equal results share a place."""
    rows = [standing(w, c) for c in w.countries.values()]
    for group in range(len(DIVISIONS)):
        for board in BOARDS:
            field = [r for r in rows if r["division"] == group and r["eligible"]]
            if board == "trade":  # volume that may be fake earns no place while it is being checked
                field = [r for r in field if not review.held(w, r["id"])]

            def key(row, board=board):
                v = row["values"]
                return v[board], v["welfare"], v["economy"]

            order = sorted((key(r) for r in field), reverse=True)
            for r in field:
                r["places"][board] = order.index(key(r)) + 1
    return rows


def close(w) -> None:
    """The last midnight of a season: medals for the first three of each age group that is large enough."""
    rules = w.rules
    season = w.minute // DAY // rules.season_days
    rows = table(w)
    for group, title in enumerate(DIVISIONS):
        for board in BOARDS:
            field = [r for r in rows if r["division"] == group and board in r["places"]]
            if len(field) < rules.award_players:
                continue
            for r in field:
                place = r["places"][board]
                if place <= 3 and r["values"][board]:
                    c = w.countries[r["id"]]
                    medal = {"season": season, "division": title, "board": board, "place": place}
                    c.heritage["medals"].append(medal | {"of": len(field)})
                    c.note(w.minute, "medal", board=board, place=place, season=season)


def remember(w, c, day: dict) -> None:
    """At the end of a day: new records, and the first time that something important happened."""
    book = c.heritage
    if not book:
        book.update(records={}, story=[{"day": c.activated // DAY + 1, "kind": "founded"}], medals=[])
    told = {(e["kind"], e.get("stage")) for e in book["story"]}
    now = [("stage", s) for s in range(2, c.stage + 1)]
    now += [("built", None)] * (c.completed > 0) + [("upgraded", None)] * (c.upgrades > 0)
    now += [("traded", None)] * (c.trades > 0) + [("contract", None)] * bool(c.pacts)
    for kind, stage in now:
        if (kind, stage) not in told:
            book["story"].append({"day": day["day"], "kind": kind} | ({"stage": stage} if stage else {}))
    for k in ("score", "gdp", "welfare", "gov"):
        if day["score"] is not None and day[k] > book["records"].get(k, [0])[0]:
            book["records"][k] = [day[k], day["day"]]
