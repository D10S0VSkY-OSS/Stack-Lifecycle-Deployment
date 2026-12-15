# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The UI language: mine, else the workspace's default, else the browser's, else es."""

import pytest

from src.composition.api_v2 import PREFIX
from src.shared_kernel.domain.locale import browser_locale, effective_locale


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("fr-FR,fr;q=0.9,en;q=0.8", "fr"),
        ("it-IT,de;q=0.5,en;q=0.7", "en"),
        ("pt-BR", "pt"),
        ("en;q=0, de", "de"),
        ("it, ja", None),
        ("", None),
        (None, None),
        ("de;q=oops, fr", "fr"),
    ],
)
def test_the_browser_language_is_the_best_supported_one(header, expected):
    assert browser_locale(header) == expected


def test_precedence_is_mine_then_the_workspace_then_the_browser_then_spanish():
    assert effective_locale("de", "fr", "en") == "de"
    assert effective_locale(None, "fr", "en") == "fr"
    assert effective_locale(None, None, "en") == "en"
    assert effective_locale(None, None, None) == "es"
    assert effective_locale("it", "xx", None) == "es"  # unknown stored values count as unset


def test_my_language_is_mine_everywhere_and_validated(acme, v2_client):
    _, bob_h = acme["people"]["bob"]
    me = f"{PREFIX}/me"
    english = {**bob_h, "accept-language": "en-GB"}
    assert v2_client.get(me, headers=english).json()["effective_locale"] == "en"
    assert (
        v2_client.put(f"{me}/preferences", json={"locale": "it"}, headers=bob_h).status_code == 422
    )
    assert v2_client.put(f"{me}/preferences", json={}, headers=bob_h).status_code == 422
    saved = v2_client.put(f"{me}/preferences", json={"locale": "de"}, headers=english).json()
    assert (saved["locale"], saved["effective_locale"]) == ("de", "de")
    assert v2_client.get(me, headers=english).json()["locale"] == "de"
    seen = acme["call"]("bob", "GET", "", headers=english).json()
    assert (seen["my_locale"], seen["effective_locale"]) == ("de", "de")
    cleared = v2_client.put(f"{me}/preferences", json={"locale": None}, headers=english).json()
    assert (cleared["locale"], cleared["effective_locale"]) == (None, "en")


def test_my_preferences_need_a_signed_in_person(v2_client):
    answer = v2_client.put(f"{PREFIX}/me/preferences", json={"locale": "en"})
    assert answer.status_code == 401


def test_an_api_key_cannot_change_its_users_language(acme, v2_client):
    created = acme["call"]("alice", "POST", "/api-keys", {"name": "k"})
    assert created.status_code == 201, created.text
    key = {"Authorization": f"Bearer {created.json()['secret']}"}
    answer = v2_client.put(f"{PREFIX}/me/preferences", json={"locale": "en"}, headers=key)
    assert answer.status_code == 403


def test_the_workspace_default_needs_manage_and_can_be_cleared(acme):
    call = acme["call"]
    french = {**acme["people"]["bob"][1], "accept-language": "fr"}
    assert call("bob", "PATCH", "/settings", {"locale": "en"}).status_code == 403
    assert call("alice", "PATCH", "/settings", {"locale": "xx"}).status_code == 422
    assert call("alice", "PATCH", "/settings", {"locale": "pt"}).status_code == 200
    bob = call("bob", "GET", "", headers=french).json()
    assert (bob["locale"], bob["my_locale"], bob["effective_locale"]) == ("pt", None, "pt")
    kept = call("alice", "PATCH", "/settings", {"cloud_view": "unified"}).json()
    assert kept["locale"] == "pt"  # a setting left out stays as it is
    cleared = call("alice", "PATCH", "/settings", {"locale": None}).json()
    assert cleared["locale"] is None
    assert call("bob", "GET", "", headers=french).json()["effective_locale"] == "fr"
