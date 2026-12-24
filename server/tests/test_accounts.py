"""Invitations, email check, recovery, the administrator's second step and limits (Stage 5, J3)."""

import asyncio
import json
import smtplib
import time
from concurrent.futures import ThreadPoolExecutor

import asyncpg
import pytest
from app.api import events, limits
from app.domain.errors import RuleError
from app.services import accounts, mail, second_step
from app.settings import Settings, load_settings
from starlette.websockets import WebSocketDisconnect
from test_claims import claim, sound

ANN = {"email": "ann@example.com", "name": "Ann", "password": "correct horse"}
NEW = "another password"


def owner(api, action, *args):
    """Something the owner does with a command on the server."""

    async def go():
        conn = await asyncpg.connect(api.database_url)
        try:
            return await action(conn, *args)
        finally:
            await conn.close()

    return asyncio.run(go())


def invited(api, note="") -> str:
    return owner(api, accounts.invite, 1, note)[0]


def join(api, **change):
    change.setdefault("invitation", None)
    change["invitation"] = change["invitation"] or invited(api)
    return api.post("auth/register", json=ANN | change)


def bearer(reply):
    return {"Authorization": f"Bearer {reply.json()['token']}"}


def login(api, password=ANN["password"], **more):
    return api.post("auth/login", json={"email": ANN["email"], "password": password} | more)


def code(reply):
    return reply.status_code, reply.json()["error"]["code"]


# --- invitations


def test_one_invitation_makes_one_account(closed_api):
    api, ticket = closed_api, invited(closed_api, "Ann from the chess club")
    assert code(api.post("auth/register", json=ANN)) == (403, "FORBIDDEN")
    assert code(join(api, invitation="AAAA-BBBB-CCCC")) == (403, "FORBIDDEN")
    assert join(api, invitation=ticket.lower().replace("-", " ")).status_code == 201  # as people type it
    assert code(join(api, invitation=ticket, email="b@example.com", name="Bob")) == (403, "FORBIDDEN")
    assert owner(api, accounts.invitations) == ["1  Ann from the chess club: used by Ann"]
    assert ticket not in str(api.sql("SELECT i::text FROM invitations i"))


def test_simultaneous_use_of_one_invitation_makes_one_account(closed_api):
    ticket = invited(closed_api)
    with ThreadPoolExecutor(6) as pool:
        replies = pool.map(
            lambda n: join(closed_api, invitation=ticket, email=f"p{n}@example.com", name=f"Player {n}"),
            range(6),
        )
    assert sorted(r.status_code for r in replies) == [201] + [403] * 5
    assert len(closed_api.sql("SELECT FROM users")) == 1


def test_a_failed_registration_does_not_use_up_the_invitation(closed_api):
    join(closed_api)
    ticket = invited(closed_api)
    assert join(closed_api, invitation=ticket, name="Other").status_code == 409  # the address is taken
    assert join(closed_api, invitation=ticket, name="Other", email="o@example.com").status_code == 201


def test_a_withdrawn_invitation_no_longer_works(closed_api):
    ticket = invited(closed_api)
    owner(closed_api, accounts.withdraw_invitation, 1)
    assert join(closed_api, invitation=ticket).status_code == 403
    with pytest.raises(RuleError):
        owner(closed_api, accounts.withdraw_invitation, 2)


def test_strangers_cannot_ask_which_addresses_play_here(closed_api):
    join(closed_api)
    known, unknown = (join(closed_api, invitation="wrong", email=e) for e in (ANN["email"], "x@example.com"))
    assert known.json()["error"]["message"] == unknown.json()["error"]["message"]


@pytest.mark.parametrize("name", ["Admin", "The Moderator", "Game Support", "former player 7"])
def test_nobody_can_pose_as_the_people_who_run_the_game(api, name):
    assert api.post("auth/register", json=ANN | {"name": name}).status_code == 422


# --- email check


def test_the_address_is_checked_before_playing(closed_api, make_planet_on):
    api, planet = closed_api, make_planet_on(closed_api)
    ann = bearer(join(api))
    [(to, purpose, secret)] = api.mails
    assert (to, purpose) == (ANN["email"], "confirm")
    assert api.get("me", headers=ann).json()["confirmed"] is False
    assert code(claim(api, planet, 0, ann)) == (403, "EMAIL_UNCONFIRMED")
    with api.websocket_connect("/api/v1/events") as socket:
        socket.send_json({"token": ann["Authorization"].split()[1], "planet": planet})
        with pytest.raises(WebSocketDisconnect):
            socket.receive_json()
    assert api.post("auth/confirm", headers=ann, json={"code": "WRONG"}).status_code == 422
    assert api.post("auth/confirm", headers=ann, json={"code": secret}).status_code == 204
    assert api.get("me", headers=ann).json()["confirmed"] is True
    assert claim(api, planet, 0, ann).status_code == 201
    assert secret not in str(api.sql("SELECT c::text FROM email_codes c"))


def test_only_the_newest_code_works_and_not_for_ever(closed_api):
    api, ann = closed_api, bearer(join(closed_api))
    assert api.post("auth/confirm/again", headers=ann).status_code == 204
    first, second = (m[2] for m in api.mails)
    assert api.post("auth/confirm", headers=ann, json={"code": first}).status_code == 422
    api.sql("UPDATE email_codes SET expires_at = now()")
    assert api.post("auth/confirm", headers=ann, json={"code": second}).status_code == 422


def test_nobody_can_guess_codes_or_flood_a_mailbox(closed_api):
    api, ann = closed_api, bearer(join(closed_api))
    guesses = [api.post("auth/confirm", headers=ann, json={"code": f"G{n}"}).status_code for n in range(6)]
    assert guesses == [422] * 5 + [429]
    assert api.post("auth/confirm", headers=ann, json={"code": api.mails[0][2]}).status_code == 429
    again = [api.post("auth/confirm/again", headers=ann).status_code for _ in range(3)]
    assert again == [204, 204, 429] and len(api.mails) == accounts.CODES_PER_PERSON


# --- recovery


def reset(api, secret, **change):
    return api.post("auth/reset", json={"email": ANN["email"], "code": secret, "password": NEW} | change)


def test_a_forgotten_password_is_replaced(closed_api):
    api, thief = closed_api, bearer(join(closed_api))
    assert api.post("auth/recover", json={"email": " ANN@example.com"}).status_code == 202
    to, purpose, secret = api.mails[-1]
    assert (to, purpose) == (ANN["email"], "recover")
    assert reset(api, secret, password="short").status_code == 422
    assert reset(api, secret).status_code == 204
    assert api.get("me", headers=thief).status_code == 401  # every session has ended
    assert login(api).status_code == 401 and login(api, NEW).status_code == 200
    assert reset(api, secret).status_code == 422  # a code works once
    assert api.get("me", headers=bearer(login(api, NEW))).json()["confirmed"]  # it reached the mailbox


def test_recovery_does_not_tell_who_has_an_account(closed_api):
    join(closed_api)
    sent = len(closed_api.mails)
    known = closed_api.post("auth/recover", json={"email": ANN["email"]})
    unknown = closed_api.post("auth/recover", json={"email": "nobody@example.com"})
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert len(closed_api.mails) == sent + 1
    wrong, nobody = reset(closed_api, "WRONG"), reset(closed_api, "WRONG", email="nobody@example.com")
    assert wrong.json()["error"]["message"] == nobody.json()["error"]["message"]


def test_recovery_codes_cannot_be_guessed(closed_api):
    join(closed_api)
    closed_api.post("auth/recover", json={"email": ANN["email"]})
    assert [reset(closed_api, f"G{n}").status_code for n in range(6)] == [422] * 5 + [429]
    assert reset(closed_api, closed_api.mails[-1][2]).status_code == 429


def test_a_server_without_email_uses_codes_from_its_owner(api):
    api.post("auth/register", json=ANN)
    assert code(api.post("auth/recover", json={"email": ANN["email"]})) == (422, "UNAVAILABLE")
    assert reset(api, owner(api, accounts.recovery_code, ANN["email"])).status_code == 204
    assert login(api, NEW).status_code == 200


# --- the administrator's second step


def test_the_digits_follow_the_standard():
    """RFC 6238, appendix B; an authenticator app shows the last six of its eight digits."""
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    for moment, shown in ((59, "287082"), (1111111109, "081804"), (20000000000, "353130")):
        assert second_step.digits(secret, moment // 30) == shown
        assert second_step.matching_step(secret, f"{shown[:3]} {shown[3:]}", moment) == moment // 30
        assert second_step.matching_step(secret, shown, moment + 90) is None


def now_digits(secret, later=0):
    return second_step.digits(secret, int(time.time() // 30) + later)


def test_an_administrator_needs_the_second_step(api):
    before = bearer(api.post("auth/register", json=ANN))
    secret = owner(api, accounts.make_admin, ANN["email"])
    assert api.get("me", headers=before).status_code == 401
    assert code(login(api, "wrong password")) == (401, "AUTHENTICATION_REQUIRED")
    assert code(login(api)) == (401, "SECOND_STEP_REQUIRED")
    good = now_digits(secret)
    reply = login(api, digits=good)
    assert reply.status_code == 200 and api.get("me", headers=bearer(reply)).json()["admin"]
    assert code(login(api, digits=good)) == (401, "AUTHENTICATION_REQUIRED")  # digits work once
    life = api.sql("SELECT expires_at - created_at AS life FROM sessions ORDER BY created_at DESC LIMIT 1")
    assert life[0]["life"] <= accounts.ADMIN_SESSION_LIFE
    owner(api, accounts.remove_admin, ANN["email"])
    assert api.get("me", headers=bearer(reply)).status_code == 401 and login(api).status_code == 200


def test_the_digits_cannot_be_guessed_even_from_many_places(api):
    api.post("auth/register", json=ANN)
    secret, codes = owner(api, accounts.make_admin, ANN["email"]), []
    wrong = f"{(int(now_digits(secret)) + 5) % 1_000_000:06}"

    async def guess(n, digits):
        pool = await asyncpg.create_pool(api.database_url, min_size=0, max_size=2)
        try:
            await accounts.sign_in(pool, ANN["email"], ANN["password"], f"10.0.0.{n}", digits)
            return "in"
        except RuleError as error:
            return error.code
        finally:
            await pool.close()

    codes = [asyncio.run(guess(n, wrong)) for n in range(6)]
    assert codes == ["AUTHENTICATION_REQUIRED"] * 5 + ["RATE_LIMITED"]
    assert asyncio.run(guess(7, now_digits(secret, 1))) == "RATE_LIMITED"


def test_a_new_password_does_not_skip_the_second_step(api):
    api.post("auth/register", json=ANN)
    owner(api, accounts.make_admin, ANN["email"])
    assert reset(api, owner(api, accounts.recovery_code, ANN["email"])).status_code == 204
    assert code(login(api, NEW)) == (401, "SECOND_STEP_REQUIRED")


# --- limits


def test_a_flood_of_requests_is_stopped(closed_api):
    ann = bearer(join(closed_api))
    codes = [closed_api.get("me", headers=ann).status_code for _ in range(200)]
    assert codes[:70] == [200] * 70 and 429 in codes
    assert closed_api.get("health").status_code == 200  # other people at the same address still get through


def test_buckets_fill_again_and_do_not_pile_up(monkeypatch):
    bucket = limits.Bucket(3, 1)
    assert [bucket.take("a", 0) for _ in range(4)] == [True, True, True, False]
    assert bucket.take("a", 1.5) and not bucket.take("a", 1.6) and bucket.take("b", 1.6)
    monkeypatch.setattr(limits, "MOST_BUCKETS", 100)
    for n in range(1000):
        bucket.take(n, 10 + n)
    assert len(bucket.levels) <= 100


def test_long_requests_are_refused(api):
    assert code(api.post("auth/register", content=b"x" * 70_000)) == (413, "TOO_LARGE")
    assert code(api.post("auth/register", content=iter([b"x"] * 9))) == (413, "TOO_LARGE")


def test_one_player_cannot_open_endless_live_connections(api, make_planet, make_players):
    planet, [ann] = make_planet(), make_players(1)
    hello, open_now = {"token": ann["Authorization"].split()[1], "planet": planet}, []
    for _ in range(events.MOST_OPEN):
        open_now.append(api.websocket_connect("/api/v1/events").__enter__())
        open_now[-1].send_json(hello)
        assert open_now[-1].receive_json()
    with api.websocket_connect("/api/v1/events") as extra:
        extra.send_json(hello)
        with pytest.raises(WebSocketDisconnect):
            extra.receive_json()
    for socket in open_now:
        socket.__exit__(None, None, None)
    with api.websocket_connect("/api/v1/events") as later:
        later.send_json(hello)
        assert later.receive_json()


# --- a player's own data


def test_players_can_download_their_data(closed_api, make_planet_on):
    api, planet = closed_api, make_planet_on(closed_api)
    ann = bearer(join(api))
    api.post("auth/confirm", headers=ann, json={"code": api.mails[0][2]})
    land = claim(api, planet, 0, ann).json()["country"]["id"]
    key = ann | {"Idempotency-Key": "my-first-key"}
    api.put(f"countries/{land}/staffing/farm", headers=key, json={"percent": 90})
    data = api.get("me/data", headers=ann).json()
    assert data["account"]["email"] == ANN["email"] and data["countries"][0]["country_name"] == "Northhaven"
    assert data["decisions"][0]["command"] == "staffing" and data["sign_ins"]
    assert not {"hash", "secret", "token"} & {w for w in json.dumps(data).replace('"', "_").split("_")}


def test_deleting_an_account_removes_the_person_but_no_money(closed_api, make_planet_on):
    api, planet = closed_api, make_planet_on(closed_api)
    ann = bearer(join(api, invitation=invited(api, "Ann Example, Oak Street")))
    api.post("auth/confirm", headers=ann, json={"code": api.mails[0][2]})
    claim(api, planet, 0, ann)
    api.post("practice", headers=ann)
    money = """SELECT account, sum(amount) FROM ledger_postings WHERE planet_id = $1::text::uuid
               GROUP BY 1 ORDER BY 1"""
    before = api.sql(money, planet)
    assert api.post("me/delete", headers=ann, json={"password": "wrong"}).status_code == 422
    assert api.post("me/delete", headers=ann, json={"password": ANN["password"]}).status_code == 204
    assert api.get("me", headers=ann).status_code == 401 and login(api).status_code == 401
    everything = str(
        [
            api.sql(f"SELECT t::text FROM {t} t")
            for t in ("users", "sessions", "invitations", "charters", "email_codes")
        ]
    )
    assert ANN["email"] not in everything and "Oak Street" not in everything and '"Ann' not in everything
    assert api.sql(money, planet) == before and len(api.sql("SELECT FROM planets")) == 1
    assert api.get(f"planets/{planet}/charters").json()["charters"][0]["claimed"]
    sent = len(api.mails)
    api.post("auth/recover", json={"email": ANN["email"]})
    assert len(api.mails) == sent
    sound(api)
    assert join(api).status_code == 201  # the address and the name are free again


# --- settings and email


def test_a_closed_server_must_be_able_to_check_addresses(tmp_path, monkeypatch):
    for key in ("DATABASE_URL", "INVITE_ONLY", "MAIL_URL", "MAIL_FROM"):
        monkeypatch.delenv(key, raising=False)
    file = tmp_path / ".env"
    file.write_text("DATABASE_URL=postgresql://x\nINVITE_ONLY=1\n")
    with pytest.raises(SystemExit, match="MAIL_URL"):
        load_settings(file)
    file.write_text("DATABASE_URL=postgresql://x\nINVITE_ONLY=1\nMAIL_URL=smtps://u:p@h\nMAIL_FROM=g@h.org\n")
    settings = load_settings(file)
    assert settings.invite_only and settings.limits and "smtps" not in repr(settings)
    with pytest.raises(SystemExit, match="smtps"):
        Settings("postgresql://x", mail_url="http://h", mail_from="g@h.org")


@pytest.mark.parametrize("scheme, kind", [("smtps", "SMTP_SSL"), ("smtp", "SMTP")])
def test_emails_are_sent_encrypted(monkeypatch, scheme, kind):
    done = []

    class Server:
        def __init__(self, host, port, **more):
            done.append((host, port, "context" in more))

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def starttls(self, context):
            done.append("starttls")

        def login(self, *who):
            done.append(who)

        def send_message(self, message):
            done.append(message)

    monkeypatch.setattr(smtplib, kind, Server)
    mail.send(f"{scheme}://me:p%40ss@mail.example.com", "g@example.com", ANN["email"], "recover", "ABCD-EFGH")
    message = done.pop()
    assert message["To"] == ANN["email"] and "ABCD-EFGH" in message.get_content()
    secure = [("mail.example.com", 465, True)] if scheme == "smtps" else [("mail.example.com", 587, False)]
    assert done == secure + ["starttls"] * (scheme == "smtp") + [("me", "p@ss")]


def test_a_broken_mail_server_is_logged_without_the_address(monkeypatch, caplog):
    def broken(*_, **__):
        raise OSError("no route to ann@example.com")

    monkeypatch.setattr(smtplib, "SMTP_SSL", broken)
    mail.send("smtps://mail.example.com", "g@example.com", ANN["email"], "confirm", "ABCD-EFGH")
    assert "could not be sent" in caplog.text and "ann@" not in caplog.text and "ABCD" not in caplog.text
