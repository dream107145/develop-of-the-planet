"""The watcher's warnings and the owner's page (Stage 5, J5)."""

import asyncio
import json
import shutil
from collections import namedtuple
from datetime import UTC, datetime, timedelta

import pytest
from app.services import moderation
from app.settings import Settings, load_settings
from app.workers import backup, watch
from test_accounts import owner
from test_backups import advance, played  # noqa: F401  (a fixture)

from deploy import new_env


class Owner:
    """Reads the watcher's emails."""

    def __init__(self, api, folder, **more):
        self.mails, self.reachable = [], True
        settings = Settings(
            api.database_url,
            mail_url="smtps://mail.example.com",
            mail_from="game@example.com",
            owner_email="owner@example.com",
            backup_folder=str(folder),
            **more,
        )
        self.watcher = watch.Watcher(settings, self.deliver)
        self.now = datetime.now(UTC)

    def deliver(self, _url, _from, to, subject, text):
        assert to == "owner@example.com"
        if self.reachable:
            self.mails.append((subject.split(". ", 1)[1], text))
        return self.reachable

    def rounds(self, count=1, **later):
        self.now += timedelta(**later)
        found = [asyncio.run(self.watcher.round_(self.now)) for _ in range(count)][-1]
        new, self.mails = self.mails, []
        return found, new


@pytest.fixture
def ann(played, tmp_path, monkeypatch):  # noqa: F811
    Disk = namedtuple("Disk", "total used free")
    monkeypatch.setattr(shutil, "disk_usage", lambda _p: Disk(100e9, 50e9, 50e9))
    played.sql("UPDATE planets SET started_at = now() - minute * interval '1 minute'")
    asyncio.run(backup.round_(Settings(played.database_url), tmp_path))
    return Owner(played, tmp_path)


def test_a_healthy_server_sends_nothing(ann, played):  # noqa: F811
    assert played.get("watch").status_code == 503  # nobody has looked yet
    assert ann.rounds(3) == ({}, [])
    assert played.get("watch").json() == {"status": "ok"}
    played.sql("UPDATE watch SET at = at - interval '6 minutes'")
    assert played.get("watch").status_code == 503  # the watcher itself has stopped


def test_a_late_clock_is_told_once_and_again_when_it_is_over(ann, played):  # noqa: F811
    played.sql("UPDATE planets SET started_at = started_at - interval '65 minutes'")
    found, mails = ann.rounds()
    assert "Nova Terra is 5 minutes late" in found["clock"] and mails == []  # perhaps only a restart
    _, [mail] = ann.rounds()
    assert mail[0] == "Problem: clock" and "5 minutes late" in mail[1]
    assert ann.rounds(3)[1] == [] and played.get("watch").status_code == 503
    advance(played, 1)
    _, [mail] = ann.rounds()
    assert mail[0] == "Fine again: clock" and played.get("watch").status_code == 200


def test_an_open_problem_is_repeated_after_a_day(ann, played):  # noqa: F811
    played.sql("UPDATE accounts SET balance = balance + 5 WHERE name = 'c000:gov'")
    _, [mail] = ann.rounds(2)
    assert mail[0] == "Problem: sums" and "c000:gov" in mail[1]
    assert ann.rounds(2, hours=23)[1][0][0] == "Problem: clock, backup"  # and only what is new
    assert "sums" in ann.rounds(1, hours=2)[1][0][0]


def test_a_mail_that_fails_is_tried_again(ann, played):  # noqa: F811
    played.sql("UPDATE planets SET started_at = started_at - interval '2 hours'")
    ann.reachable = False
    assert ann.rounds(2)[1] == []
    ann.reachable = True
    assert ann.rounds()[1][0][0] == "Problem: clock"


def test_backups_disk_and_server(ann, played, tmp_path, monkeypatch):  # noqa: F811
    assert "from" in ann.rounds(1, minutes=16)[0]["backup"]
    ann.now -= timedelta(minutes=16)
    backup.note(tmp_path, drill_error="The sums are wrong", backup_error="pg_dump failed")
    for file in tmp_path.glob("planet-*"):
        file.unlink()
    Disk = namedtuple("Disk", "total used free")
    monkeypatch.setattr(shutil, "disk_usage", lambda _p: Disk(100e9, 90e9, 10e9))
    ann.watcher.settings = Settings(
        played.database_url, backup_folder=str(tmp_path), backup_copy_to="x:y", game_url="http://127.0.0.1:1"
    )
    found, _ = ann.rounds()
    assert found.keys() == {"backup", "copy", "drill", "disk", "server"}
    assert found["backup"] == "There is no backup at all. Last error: pg_dump failed"
    assert found["disk"] == "The disk is nearly full: 10.0 GB of 100 GB free."


def test_a_lost_database_is_told(ann):
    ann.watcher.settings = Settings(
        "postgresql://nobody:x@127.0.0.1:1/none",
        mail_url="smtps://mail.example.com",
        mail_from="game@example.com",
        owner_email="owner@example.com",
    )
    _, [mail] = ann.rounds(2)
    assert mail[0] == "Problem: database"


def test_a_report_reaches_the_owner_but_is_no_fault_of_the_server(ann, played):  # noqa: F811
    async def report(conn):
        user = await conn.fetchval("SELECT owner_id FROM charters WHERE slot = 1")
        await moderation.report(conn, user, played.planet, 0, "country", "offensive", "")

    owner(played, report)
    _, [mail] = ann.rounds(2)
    assert mail[0] == "Something waits for you" and "1 reported names" in mail[1]
    assert played.get("watch").status_code == 200


def test_the_owner_sees_how_the_planet_is_doing(ann, played):  # noqa: F811
    ann.rounds()
    admin = played.players[1]
    assert played.get("admin/overview", headers=admin).status_code == 403
    played.sql(
        """UPDATE users SET role = 'admin', second_secret = 'x'
           WHERE id = (SELECT owner_id FROM charters WHERE slot = 1)"""
    )
    d = played.get("admin/overview", headers=admin).json()
    assert d["watch"]["running"] and d["watch"]["problems"] == {} and d["watch"]["facts"]["backups"] == 1
    [p] = d["planets"]
    assert (p["day"], p["hour"]) == (2, 6) and p["countries"] == {"players": 2, "computers": 0, "free": 2}
    [day] = p["days"]
    assert day["day"] == 1 and day["computers"] is None
    assert day["players"]["countries"] == 2 and day["players"]["solvent"] == 100
    total = -played.sql("SELECT balance FROM accounts WHERE name = 'genesis'")[0]["balance"] // 100
    assert abs(sum(p["money"].values()) - total) <= len(p["money"])
    assert {r["good"] for r in p["prices"]} >= {"food", "steel"}
    assert all(50 <= r["low"] <= r["middle"] <= r["high"] <= 200 for r in p["prices"])
    assert "example.com" not in json.dumps(d)


def test_the_page_itself_holds_nothing_and_loads_nothing_from_elsewhere(api):
    for name in ("owner", "owner.js", "owner.css"):
        page = api.get(f"http://testserver/{name}")
        assert page.status_code == 200 and "default-src 'none'" in page.headers["content-security-policy"]
        assert "https://" not in page.text and "innerHTML" not in page.text


def test_new_settings_have_new_passwords_and_are_never_overwritten(tmp_path, monkeypatch):
    new_env.main(tmp_path)
    text = (tmp_path / ".env").read_text()
    values = dict(line.split("=", 1) for line in text.splitlines() if "=" in line and line[0] != "#")
    secrets = [values[k] for k in ("POSTGRES_PASSWORD", "GAME_PASSWORD", "KEEPER_PASSWORD")]
    assert len(set(secrets)) == 3 and all(len(s) == 48 for s in secrets)
    with pytest.raises(SystemExit, match="Nothing was changed"):
        new_env.main(tmp_path)
    assert (tmp_path / ".env").read_text() == text
    for key in ("DATABASE_URL", "INVITE_ONLY", "MAIL_URL", "MAIL_FROM", "OWNER_EMAIL"):
        monkeypatch.delenv(key, raising=False)
    (tmp_path / ".env").write_text("DATABASE_URL=postgresql://x\n" + text)
    assert load_settings(tmp_path / ".env").owner_email == values["OWNER_EMAIL"]
