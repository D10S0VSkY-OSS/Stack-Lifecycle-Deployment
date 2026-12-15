# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from datetime import datetime, timedelta

from src.composition.api_v2 import PREFIX
from src.identity.domain import cli_login as rules
from test_unit.test_v2_ssh_accounts import acme, api, checks  # noqa: F401 (fixtures)

START, POLL = f"{PREFIX}/cli/logins", f"{PREFIX}/cli/logins/token"


def test_codes_are_random_and_forgiving_to_type():
    one, two = rules.new_grant(), rules.new_grant()
    assert one.device_code != two.device_code and len(one.device_code) >= 40
    assert rules.normalized(one.user_code.lower().replace("-", " ")) == one.user_code.replace(
        "-", ""
    )


def test_a_poll_waits_slows_down_and_ends():
    now = datetime(2026, 1, 1)
    later = now + timedelta(minutes=5)
    assert rules.poll_answer(rules.PENDING, later, None, now) == "pending"
    assert rules.poll_answer(rules.PENDING, later, now - timedelta(seconds=1), now) == "slow_down"
    assert rules.poll_answer(rules.PENDING, now, None, now) == "expired"
    assert rules.poll_answer(rules.APPROVED, later, None, now) == "approved"
    assert rules.poll_answer(rules.ISSUED, later, None, now) == "used"
    assert rules.poll_answer(rules.DENIED, later, None, now) == "denied"


def test_the_cli_gets_a_token_only_after_a_person_approves(api, acme):  # noqa: F811
    started = api.post(START, json={"client": "cs on laptop"})
    assert started.status_code == 200, started.text
    grant = started.json()
    device = {"device_code": grant["device_code"]}
    assert api.post(POLL, json=device).json() == {
        "status": "pending",
        "access_token": None,
        "token_type": None,
    }
    # The person sees the request in the portal, then approves it.
    shown = api.get(f"{START}/pending", params={"user_code": grant["user_code"]}, headers=acme["h"])
    assert "client" not in shown.json()  # what the CLI calls itself is never shown
    decided = api.post(
        f"{START}/decision",
        json={"user_code": grant["user_code"], "approve": True},
        headers=acme["h"],
    )
    assert decided.status_code == 204
    issued = api.post(POLL, json=device).json()
    assert issued["status"] == "approved" and issued["access_token"]
    me = api.get(f"{PREFIX}/me", headers={"Authorization": f"Bearer {issued['access_token']}"})
    assert me.status_code == 200
    assert api.post(POLL, json=device).json()["status"] == "used"  # one credential only


def test_a_denied_or_unknown_code_gets_nothing(api, acme):  # noqa: F811
    grant = api.post(START, json={}).json()
    body = {"user_code": grant["user_code"], "approve": False}
    assert api.post(f"{START}/decision", json=body, headers=acme["h"]).status_code == 204
    assert api.post(POLL, json={"device_code": grant["device_code"]}).json()["status"] == "denied"
    again = api.post(f"{START}/decision", json={**body, "approve": True}, headers=acme["h"])
    assert again.status_code == 404
    assert api.post(f"{START}/decision", json=body).status_code == 401  # needs a session
    assert api.post(POLL, json={"device_code": "x" * 43}).status_code == 422
