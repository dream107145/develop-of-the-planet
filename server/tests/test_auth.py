from concurrent.futures import ThreadPoolExecutor

import pytest
from app.services import accounts

ANN = {"email": "Ann@Example.com", "name": "Ann", "password": "correct horse"}


def register(api, **change):
    return api.post("auth/register", json=ANN | change)


def login(api, password=ANN["password"], email=ANN["email"]):
    return api.post("auth/login", json={"email": email, "password": password})


def bearer(response):
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_register_sign_in_and_sign_out(api):
    first = register(api)
    assert first.status_code == 201
    me = api.get("me", headers=bearer(first)).json()
    assert me["email"] == "ann@example.com" and me["name"] == "Ann" and "password" not in str(me)
    second = login(api, email=" ann@example.COM ")
    assert api.post("auth/logout", headers=bearer(first)).status_code == 204
    assert api.get("me", headers=bearer(first)).status_code == 401
    assert api.get("me", headers=bearer(second)).status_code == 200


def test_sign_out_everywhere_only_affects_that_user(api):
    ann = [register(api), login(api)]
    bob = register(api, email="bob@example.com", name="Bob")
    api.post("auth/logout-everywhere", headers=bearer(ann[0]))
    assert [api.get("me", headers=bearer(s)).status_code for s in ann] == [401, 401]
    assert api.get("me", headers=bearer(bob)).json()["name"] == "Bob"


def test_secrets_are_stored_only_as_hashes(api):
    token = register(api).json()["token"]
    stored = str(api.sql("SELECT u::text, s::text FROM users u JOIN sessions s ON s.user_id = u.id"))
    assert "$argon2id$" in stored
    assert ANN["password"] not in stored and token not in stored


@pytest.mark.parametrize("header", [None, "Bearer nonsense", "Basic abc", "Bearer "])
def test_bad_credentials_are_refused(api, header):
    r = api.get("me", headers={"Authorization": header} if header else {})
    assert r.status_code == 401 and r.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_sessions_expire(api):
    session = register(api)
    api.sql("UPDATE sessions SET expires_at = now() - interval '1 second'")
    assert api.get("me", headers=bearer(session)).status_code == 401


def test_wrong_password_and_unknown_email_look_the_same(api):
    register(api)
    wrong, unknown = login(api, "wrong password"), login(api, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_repeated_guessing_is_stopped_even_with_the_right_password(api):
    register(api)
    guesses = [login(api, f"guess {n}").status_code for n in range(accounts.FAILURES_PER_PAIR + 1)]
    assert guesses == [401] * accounts.FAILURES_PER_PAIR + [429]
    assert login(api).status_code == 429
    api.sql("UPDATE attempts SET at = at - interval '16 minutes'")
    assert login(api).status_code == 200


def test_parallel_guessing_cannot_slip_under_the_limit(api):
    register(api)
    with ThreadPoolExecutor(16) as pool:
        codes = list(pool.map(lambda n: login(api, f"guess {n}").status_code, range(16)))
    assert codes.count(401) <= accounts.FAILURES_PER_PAIR and codes.count(429) >= 11


def test_successful_sign_ins_do_not_lock_the_player_out(api):
    register(api)
    assert {login(api).status_code for _ in range(accounts.FAILURES_PER_ADDRESS + 3)} == {200}


@pytest.mark.parametrize(
    "change, status",
    [
        ({"email": "ANN@example.com", "name": "Other"}, 409),
        ({"email": "other@example.com", "name": "aNN"}, 409),
        ({"email": "not an email"}, 422),
        ({"email": "x@example.com", "name": "a"}, 422),
        ({"email": "x@example.com", "name": "<b>bold</b>"}, 422),
        ({"email": "x@example.com", "name": "Xavier", "password": "short"}, 422),
    ],
)
def test_bad_registrations_are_refused(api, change, status):
    register(api)
    r = register(api, **change)
    assert r.status_code == status and r.json()["error"]["message"]


def test_simultaneous_registrations_create_one_account(api):
    with ThreadPoolExecutor(6) as pool:
        codes = sorted(pool.map(lambda _: register(api).status_code, range(6)))
    assert codes == [201] + [409] * 5
    assert len(api.sql("SELECT FROM users")) == 1
