"""Every action of the server against every role (doc 07, Stage 5 J3).

A new route must be added to the table below, or the first test fails.
"""

import time

import pytest
from app.services import accounts, second_step
from test_accounts import owner
from test_claims import BODY, claim
from test_commands import FARM

ROLES = ("nobody", "unconfirmed", "suspended", "player", "president", "administrator")
MAY = {
    "everyone": set(ROLES),
    "account": set(ROLES[1:]),  # also before the address is confirmed, or while suspended
    "leaver": set(ROLES[1:5]),  # an administrator must give up that role first
    "player": set(ROLES[3:]),
    "president": {"president"},
    "administrator": {"administrator"},
}
SALE = {"resource": "food", "side": "sell", "lots": 1, "price_minor": 150_000, "hours": 24}
DEAL = {"side": "sell", "resource": "food", "lots": 1, "price_minor": 170_000, "days": 2, "partner_slot": 1}
BUY = {"resource": "food", "lots": 1, "payer": "companies"}
AUTO = {"on": False, "rules": [], "pause_without_materials": False, "plan": [], "plan_cap_minor": 0}
LOGIN = {"email": "x@example.com", "password": "some password"}
LAND, WORLD = "/countries/{country_id}", "/planets/{planet_id}"
ROUTES = {
    "GET /health": ("everyone", None),
    "POST /auth/register": ("everyone", LOGIN | {"name": "a"}),
    "POST /auth/login": ("everyone", None),
    "POST /auth/recover": ("everyone", {"email": "x@example.com"}),
    "POST /auth/reset": ("everyone", LOGIN | {"code": "x"}),
    f"GET {WORLD[:8]}": ("everyone", None),
    f"GET {WORLD}/map": ("everyone", None),
    f"GET {WORLD}/charters": ("everyone", None),
    f"GET {WORLD}/rankings": ("everyone", None),
    f"GET {WORLD}/countries/{{slot}}/profile": ("everyone", None),
    "GET /me": ("account", None),
    "GET /me/data": ("account", None),
    "POST /me/delete": ("leaver", {"password": "wrong"}),
    "POST /auth/confirm": ("account", {"code": "x"}),
    "POST /auth/confirm/again": ("account", None),
    "POST /auth/logout": ("account", None),
    "POST /auth/logout-everywhere": ("account", None),
    "GET /me/decisions": ("account", None),
    "POST /me/decisions/{decision}/appeal": ("account", {"text": "This is my real name."}),
    f"POST {WORLD}/countries/{{slot}}/report": ("player", {"what": "country", "reason": "other"}),
    "GET /watch": ("everyone", None),
    "GET /admin/overview": ("administrator", None),
    "GET /admin/moderation": ("administrator", None),
    "GET /me/countries": ("player", None),
    "GET /practice": ("player", None),
    "POST /practice": ("player", None),
    "POST /practice/read": ("player", {"step": 1}),
    "POST /practice/advance": ("player", {"hours": 1}),
    "DELETE /practice": ("player", None),
    f"POST {WORLD}/charters/{{slot}}/claim": ("player", BODY),
    f"GET {LAND}/dashboard": ("president", None),
    f"GET {LAND}/management": ("president", None),
    f"GET {LAND}/ledger": ("president", None),
    f"GET {LAND}/trade": ("president", None),
    f"GET {LAND}/autopilot": ("president", None),
    f"PUT {LAND}/autopilot": ("president", AUTO),
    f"POST {LAND}/construction/preview": ("president", {"type": "farm"}),
    f"POST {LAND}/projects": ("president", FARM),
    f"POST {LAND}/projects/{{project_id}}/cancel": ("president", None),
    f"POST {LAND}/towns/preview": ("president", {"x": 1, "y": 1}),
    f"POST {LAND}/towns": ("president", {"x": 1, "y": 1, "max_price_minor": 1}),
    f"PUT {LAND}/staffing/{{building}}": ("president", {"percent": 90}),
    f"POST {LAND}/policies/income_tax/preview": ("president", {"percent": 12}),
    f"PUT {LAND}/policies/income_tax": ("president", {"percent": 12}),
    f"POST {LAND}/purchases/preview": ("president", BUY),
    f"POST {LAND}/purchases": ("president", BUY | {"max_total_minor": 1}),
    f"POST {LAND}/orders/preview": ("president", SALE),
    f"POST {LAND}/orders": ("president", SALE),
    f"POST {LAND}/orders/{{order_id}}/cancel": ("president", None),
    f"POST {LAND}/contracts/preview": ("president", DEAL),
    f"POST {LAND}/contracts": ("president", DEAL),
    f"POST {LAND}/contracts/{{contract_id}}/accept": ("president", {"payer": "companies"}),
    f"POST {LAND}/contracts/{{contract_id}}/end": ("president", None),
}


def all_routes(app) -> set[str]:
    paths = app.openapi()["paths"]
    return {f"{m.upper()} {p.removeprefix('/api/v1')}" for p, methods in paths.items() for m in methods}


def test_every_route_is_in_the_table(api):
    assert all_routes(api.app) == set(ROUTES)


@pytest.fixture
def world(closed_api, make_planet_on, make_players_on):
    """A player per role. The country in every path belongs to the president."""
    api = closed_api
    api.planet = make_planet_on(api, 4)
    unconfirmed, suspended, player, president, admin = make_players_on(api, 5)
    names = {r["name"]: r["id"] for r in api.sql("SELECT id, name FROM users")}
    api.sql("UPDATE users SET email_confirmed_at = now()")
    me = api.get("me", headers=unconfirmed).json()
    api.sql("UPDATE users SET email_confirmed_at = NULL WHERE id = $1", names[me["name"]])
    api.sql(
        "UPDATE users SET suspended_until = 'infinity' WHERE id = $1",
        names[api.get("me", headers=suspended).json()["name"]],
    )
    api.land = claim(api, api.planet, 0, president).json()["country"]["id"]
    api.sql(
        "UPDATE users SET role = 'admin', second_secret = 'x' WHERE id = $1",
        names[api.get("me", headers=admin).json()["name"]],
    )
    api.who = dict(zip(ROLES, ({}, unconfirmed, suspended, player, president, admin), strict=True))
    return api


@pytest.mark.parametrize("role", ROLES)
def test_only_the_right_roles_get_through(world, role):
    world.app.state.settings.__dict__["limits"] = False
    for number, (route, (group, body)) in enumerate(
        sorted(ROUTES.items(), key=lambda r: "logout" in r[0])  # these end the session, so they come last
    ):
        if role != "nobody" and "logout-everywhere" in route:
            continue  # its session has just ended; test_auth.py covers this
        method, path = route.split()
        path = path.format(
            country_id=world.land,
            planet_id=world.planet,
            slot=2 if "claim" in path else 0,
            project_id=1,
            order_id=1,
            contract_id=1,
            decision=1,
            building="farm",
        )
        headers = world.who[role] | {"Idempotency-Key": f"matrix-{number:04}"}
        reply = world.request(method, path[1:], headers=headers, json=body)
        assert reply.status_code != 429, route
        # The watch says 503 as long as no watcher runs.
        assert reply.status_code < 500 or route == "GET /watch", (route, reply.text)
        refused = reply.status_code in (401, 403) and route != "POST /auth/register"
        assert refused == (role not in MAY[group]), (role, route, reply.status_code, reply.text)
        if refused:  # and for the right reason
            wanted = {"nobody": "AUTHENTICATION_REQUIRED", "unconfirmed": "EMAIL_UNCONFIRMED"}
            wanted["suspended"] = "SUSPENDED"
            assert reply.json()["error"]["code"] == wanted.get(role, "FORBIDDEN"), route


def test_a_role_is_only_given_on_the_server(api):
    """No request can raise a role; the owner does it with a command, and signing in needs both steps."""
    who = {"email": "ann@example.com", "name": "Ann", "password": "correct horse", "role": "admin"}
    api.post("auth/register", json=who)
    assert api.sql("SELECT role FROM users")[0]["role"] == "player"
    secret = owner(api, accounts.make_admin, who["email"])
    digits = second_step.digits(secret, int(time.time() // 30))
    assert api.post("auth/login", json=who | {"digits": digits}).status_code == 200
