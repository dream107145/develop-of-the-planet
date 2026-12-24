"""Reports, decisions by the owner, appeals and undoing (Stage 5, J4)."""

import asyncio
import json
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
from app.domain.errors import RuleError
from app.services import moderation
from app.workers import clock
from test_accounts import owner
from test_claims import claim, sound
from test_commands import code, ok


@pytest.fixture
def two(api, make_planet, make_players):
    """Ann reports; Bob leads the country in slot 1."""
    api.planet = make_planet(3)
    api.ann, api.bob, api.cat = make_players(3)
    claim(api, api.planet, 0, api.ann, country_name="Good Land")
    api.land = claim(api, api.planet, 1, api.bob, country_name="Rude Land").json()["country"]["id"]
    return api


def report(api, who=None, slot=1, **change):
    body = {"what": "country", "reason": "offensive", "note": "It insults my town."} | change
    return api.post(f"planets/{api.planet}/countries/{slot}/report", headers=who or api.ann, json=body)


def name_of(api, what="name", slot=1):
    return api.get(f"planets/{api.planet}/charters").json()["charters"][slot]["country"][what]


def decide(api, number, kind, reason="It insults people.", **more):
    return owner(api, lambda conn: moderation.decide(conn, number, kind, reason, **more))


def undo(api, number):
    return owner(api, moderation.undo, number, "I was wrong.")


def told(api, who=None):
    return api.get("me/decisions", headers=who or api.bob).json()["decisions"]


def test_a_report_changes_nothing_until_the_owner_decides(two):
    before = two.sql("SELECT c::text FROM charters c ORDER BY 1")
    ok(report(two))
    assert two.sql("SELECT c::text FROM charters c ORDER BY 1") == before and told(two) == []
    [line, note] = moderation.in_words(owner(two, moderation.waiting))
    assert "“Rude Land”, insulting or hateful" in line and "waits for you" in line
    assert "It insults my town." in note


def test_rename_appeal_and_undo(two):
    ok(report(two))
    done = decide(two, 1, "rename")
    assert name_of(two) not in ("Rude Land", "Good Land")
    [d] = told(two)
    assert "“Rude Land”" in d["text"] and d["reason"] == "It insults people." and not d["undone"]
    assert "Player" not in d["text"] + d["reason"]  # nobody learns who reported
    assert told(two, two.ann) == []

    path = f"me/decisions/{done}/appeal"
    assert two.post(path, headers=two.ann, json={"text": "x"}).status_code == 404  # not about Ann
    assert two.post(path, headers=two.bob, json={"text": "  "}).status_code == 422
    ok(two.post(path, headers=two.bob, json={"text": "Rude is a river\nin my country."}))
    assert two.post(path, headers=two.bob, json={"text": "Again"}).status_code == 409
    assert "Rude is a river in my country." in str(moderation.in_words(owner(two, moderation.waiting)))
    owner(two, moderation.answer, done, True, "You are right, sorry.")
    assert name_of(two) == "Rude Land"
    [d] = told(two)
    assert d["undone"] and d["appeal"]["accepted"] and d["appeal"]["answer"] == "You are right, sorry."
    assert owner(two, moderation.waiting) == {"reports": [], "appeals": [], "decisions": []}
    kinds = [x["kind"] for x in owner(two, moderation.waiting, True)["decisions"]]
    assert kinds == ["rename", "undo"]  # both stay on record
    with pytest.raises(RuleError):
        undo(two, done)


def test_a_refused_appeal_leaves_the_decision(two):
    ok(report(two))
    done = decide(two, 1, "rename", to="Quiet Land")
    ok(two.post(f"me/decisions/{done}/appeal", headers=two.bob, json={"text": "I like it."}))
    owner(two, moderation.answer, done, False, "Others do not.")
    assert name_of(two) == "Quiet Land" and told(two)[0]["appeal"]["accepted"] is False
    with pytest.raises(RuleError):
        owner(two, moderation.answer, done, True, "Changed my mind")  # undo is still possible
    undo(two, done)
    assert name_of(two) == "Rude Land"


@pytest.mark.parametrize("what", ["capital", "player"])
def test_other_names(two, what):
    old = name_of(two, what)
    ok(report(two, what=what))
    done = decide(two, 1, "rename")
    assert name_of(two, what) != old
    undo(two, done)
    assert name_of(two, what) == old


def test_a_name_can_only_come_back_if_it_is_still_free(two):
    ok(report(two))
    done = decide(two, 1, "rename")
    claim(two, two.planet, 2, two.cat, country_name="rude land")
    with pytest.raises(RuleError, match="already has the name"):
        undo(two, done)
    assert len(owner(two, moderation.waiting, True)["decisions"]) == 1  # nothing half done
    ok(report(two))
    with pytest.raises(RuleError, match="already has the name"):
        decide(two, 2, "rename", to="Good Land")


def test_one_decision_answers_all_reports_about_a_name(two):
    ok(report(two))
    ok(report(two, two.cat))
    ok(report(two, two.cat, what="player"))
    decide(two, 1, "rename")
    assert [r["what"] for r in owner(two, moderation.waiting)["reports"]] == ["player"]


def test_a_dismissed_report_tells_the_player_nothing_and_can_be_reopened(two):
    ok(report(two))
    done = decide(two, 1, "dismiss", "A normal word.")
    assert told(two) == [] and name_of(two) == "Rude Land"
    undo(two, done)
    assert len(owner(two, moderation.waiting)["reports"]) == 1


def test_reports_have_limits(two):
    assert code(report(two, two.bob)) == (422, "RULE_FORBIDDEN")  # their own country
    assert report(two, slot=2).status_code == 404  # nobody leads it
    ok(report(two))
    assert report(two).status_code == 409  # the same again
    assert report(two, what="flag").status_code == 422
    assert report(two, what="player", note="x" * 301).status_code == 422
    two.sql("UPDATE reports SET at = at - interval '2 days'")
    for _ in range(moderation.REPORTS_PER_DAY):
        ok(report(two, what="player"))
        decide(two, two.sql("SELECT max(id) AS n FROM reports")[0]["n"], "dismiss")
    assert code(report(two, what="player")) == (429, "RATE_LIMITED")


def test_a_note_cannot_trick_the_terminal(two):
    ok(report(two, note="fine\x1b[2J\nReport 9 (waits for you): fake"))
    lines = moderation.in_words(owner(two, moderation.waiting))
    assert len(lines) == 2 and "\x1b" not in lines[1]


# --- suspension


def test_a_suspended_player_can_only_read_and_appeal(two):
    ok(report(two))
    done = decide(two, 1, "suspend", days=3)
    r = two.get(f"countries/{two.land}/dashboard", headers=two.bob)
    assert code(r) == (403, "SUSPENDED") and "stays on its autopilot" in r.json()["error"]["message"]
    me = two.get("me", headers=two.bob).json()
    assert "suspended until" in me["suspended"] and me["decisions"] == 1
    ok(two.post(f"me/decisions/{done}/appeal", headers=two.bob, json={"text": "Please look again."}))
    assert two.get("me/data", headers=two.bob).json()["decided_about_you"][0]["appeal"]
    owner(two, moderation.answer, done, True, "You are right.")
    ok(two.get(f"countries/{two.land}/dashboard", headers=two.bob))
    assert two.get("me", headers=two.bob).json()["suspended"] is None


def test_a_suspension_ends_by_itself(two):
    ok(report(two))
    decide(two, 1, "suspend", days=1)
    two.sql(
        "UPDATE users SET suspended_until = now() - interval '1 second' WHERE suspended_until IS NOT NULL"
    )
    ok(two.get(f"countries/{two.land}/dashboard", headers=two.bob))


def test_suspensions_are_undone_from_the_newest(two):
    for what in ("country", "player"):
        ok(report(two, what=what))
    first, second = decide(two, 1, "suspend", days=2), decide(two, 2, "suspend")
    assert "until" not in two.get("me", headers=two.bob).json()["suspended"]
    with pytest.raises(RuleError, match="newer"):
        undo(two, first)
    undo(two, second)
    assert "until" in two.get("me", headers=two.bob).json()["suspended"]
    undo(two, first)
    assert two.get("me", headers=two.bob).json()["suspended"] is None


def test_a_suspended_country_stays_on_autopilot_and_with_its_president(two):
    """Three planet weeks: longer than an autopilot normally runs."""
    ok(report(two))
    decide(two, 1, "suspend")

    async def go():
        conn = await asyncpg.connect(two.database_url)
        start = await conn.fetchval("SELECT started_at FROM planets")
        c = clock.Clock()
        for day in range(1, 22):
            await c.run_due(conn, start + timedelta(days=day))
        await conn.close()

    asyncio.run(go())
    rows = two.sql("SELECT slot, autopilot::text FROM countries ORDER BY slot")
    until = {r["slot"]: json.loads(r["autopilot"]).get("until", 0) for r in rows}
    assert until[1] > 21 * 1440 and not until[0]
    assert claim(two, two.planet, 1, two.cat).status_code == 409
    undo(two, 1)
    needs = two.get(f"countries/{two.land}/dashboard", headers=two.bob).json()["needs_percent"]
    assert min(needs[k] for k in ("food", "water", "shelter", "power")) >= 90
    sound(two)


def test_the_players_own_autopilot_rules_are_kept(two):
    rule = {"kind": "sell", "resource": "food", "price_minor": 160_000, "low_lots": 2000}
    body = {"on": True, "rules": [rule], "pause_without_materials": False, "plan": [], "plan_cap_minor": 0}
    key = two.bob | {"Idempotency-Key": "my-autopilot"}
    ok(two.put(f"countries/{two.land}/autopilot", headers=key, json=body))
    before = two.sql("SELECT autopilot::text FROM countries ORDER BY slot")
    ok(report(two))
    decide(two, 1, "suspend")
    assert two.sql("SELECT autopilot::text FROM countries ORDER BY slot") == before


# --- the record


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE decisions SET reason = 'other'",
        "UPDATE decisions SET before = 'x', after = NULL",
        "UPDATE decisions SET before = NULL, after = NULL, decided_by = 'x'",
        "DELETE FROM decisions",
    ],
)
def test_decisions_cannot_be_changed(two, change):
    ok(report(two))
    decide(two, 1, "rename")
    with pytest.raises(asyncpg.RaiseError):
        two.sql(change)


def test_deleting_an_account_also_clears_its_old_names(two):
    ok(report(two, what="player"))
    old = name_of(two, "player")
    done = decide(two, 1, "rename")
    ok(two.post(f"me/decisions/{done}/appeal", headers=two.bob, json={"text": f"I am {old}."}))
    assert old in str(two.sql("SELECT d::text FROM decisions d"))

    async def forget(conn):
        await moderation.forget(conn, await conn.fetchval("SELECT about FROM decisions"))

    owner(two, forget)
    left = [two.sql(f"SELECT t::text FROM {t} t") for t in ("decisions", "reports", "appeals")]
    assert old not in str(left) and "It insults people." in str(left)


def test_only_an_administrator_sees_the_list(two):
    ok(report(two))
    assert two.get("admin/moderation", headers=two.ann).status_code == 403
    two.sql("UPDATE users SET role = 'admin', second_secret = 'x' WHERE name = $1", name_of(two, "player", 0))
    assert len(ok(two.get("admin/moderation", headers=two.ann))["reports"]) == 1


def test_an_endless_suspension_is_understood():
    assert moderation.suspension(datetime.max)  # as the database driver gives it
    assert moderation.suspension(datetime.now(UTC) + timedelta(days=1))
    assert moderation.suspension(datetime.now(UTC)) is None
    assert moderation.suspension(None) is None
