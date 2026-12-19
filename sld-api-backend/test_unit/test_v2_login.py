# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Password sign-in and first-user setup in /api/v2, public by declaration."""

from config.api import settings
from src.composition.api_v2 import PREFIX
from src.composition.v1_workspace import default_workspace
from src.identity.infrastructure import device_tokens
from src.identity.infrastructure.setup_code import setup_code

STRONG = "Correct-Horse-9-Battery"


def test_setup_creates_the_first_user_once_then_signs_in(v2_client, sqlite_db, monkeypatch):
    monkeypatch.setattr(settings, "PUBLIC_URL", "http://127.0.0.1:3110")
    default_workspace(sqlite_db)  # what the bootstrap seeds on a fresh install
    created = v2_client.post(f"{PREFIX}/setup", json={"password": STRONG})
    assert created.status_code == 201, created.text
    assert created.json()["username"] == settings.INIT_USER["username"]
    again = v2_client.post(f"{PREFIX}/setup", json={"password": STRONG})
    assert again.status_code == 409
    body = {"username": settings.INIT_USER["username"], "password": STRONG}
    signed = v2_client.post(f"{PREFIX}/auth/token", json=body)
    assert signed.status_code == 200 and signed.json()["access_token"]
    assert signed.headers.get(device_tokens.DEVICE_HEADER)
    token = signed.json()["access_token"]
    me = v2_client.get(f"{PREFIX}/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["username"] == settings.INIT_USER["username"]
    bearer = {"Authorization": f"Bearer {token}"}
    listed = v2_client.get(f"{PREFIX}/workspaces", headers=bearer).json()["items"]
    assert [w["slug"] for w in listed] == ["default"]
    assert v2_client.get(f"{PREFIX}/platform/users", headers=bearer).status_code == 200


def test_setup_takes_the_name_chosen_and_closes_for_good(v2_client, sqlite_db, monkeypatch):
    monkeypatch.setattr(settings, "PUBLIC_URL", "http://localhost:3110")
    default_workspace(sqlite_db)
    state = {"needed": True, "code_required": False}
    assert v2_client.get(f"{PREFIX}/setup").json() == state
    body = {"username": "diana", "password": STRONG}
    assert v2_client.post(f"{PREFIX}/setup", json=body).json()["username"] == "diana"
    assert v2_client.get(f"{PREFIX}/setup").json()["needed"] is False
    # Another name is refused too: the configured first user being absent opens nothing.
    assert v2_client.post(f"{PREFIX}/setup", json={"password": STRONG}).status_code == 409


def test_setup_asks_for_the_code_when_others_can_reach_the_install(
    v2_client, sqlite_db, monkeypatch
):
    default_workspace(sqlite_db)
    monkeypatch.setattr(settings, "PUBLIC_URL", "https://stacks.example.com")
    assert v2_client.get(f"{PREFIX}/setup").json()["code_required"] is True
    for code in ({}, {"code": "nó"}):
        refused = v2_client.post(f"{PREFIX}/setup", json={"password": STRONG, **code})
        assert refused.status_code == 403
    body = {"password": STRONG, "code": setup_code()}
    assert v2_client.post(f"{PREFIX}/setup", json=body).status_code == 201


def test_a_wrong_password_is_refused(v2_client, make_user):
    make_user("alice")
    refused = v2_client.post(f"{PREFIX}/auth/token", json={"username": "alice", "password": "no"})
    assert refused.status_code == 403  # as v1 answered


def test_an_unknown_user_gets_the_same_answer_as_a_wrong_password(v2_client):
    body = {"username": "nobody-here", "password": "no"}
    refused = v2_client.post(f"{PREFIX}/auth/token", json=body)
    assert refused.status_code == 403
    assert refused.json()["detail"] == "Incorrect username or password"
