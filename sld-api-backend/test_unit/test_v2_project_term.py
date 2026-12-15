# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a workspace calls its projects: presets, custom words, who may change it."""

import pytest

from src.tenancy.domain.project_term import is_label, term_of

APP = {"key": "application", "singular": "aplicación", "plural": "aplicaciones", "gender": "f"}
CUENTA = {"key": "custom", "singular": "cuenta", "plural": "cuentas", "gender": "f"}


def settings(ws, who, term):
    return ws["call"](who, "PATCH", "/settings", {"project_term": term})


@pytest.fixture
def ws(acme):
    return acme


def test_a_new_workspace_says_project(ws):
    term = ws["call"]("alice", "GET", "").json()["project_term"]
    assert term == {"key": "project", "singular": "proyecto", "plural": "proyectos", "gender": "m"}


def test_owner_picks_a_preset_and_members_see_it_in_the_list(ws, v2_client):
    saved = settings(ws, "alice", {"key": "application"})
    assert saved.status_code == 200, saved.text
    assert saved.json()["project_term"] == APP
    _, bob_h = ws["people"]["bob"]
    listed = v2_client.get("/api/v2/workspaces", headers=bob_h)
    assert listed.json()["items"][0]["project_term"] == APP


def test_custom_words_are_kept_trimmed(ws):
    body = {**CUENTA, "singular": "  cuenta "}
    assert settings(ws, "alice", body).json()["project_term"] == CUENTA


@pytest.mark.parametrize(
    "term",
    [
        {"key": "custom", "singular": "cuenta", "plural": "cuentas"},  # no gender
        {"key": "custom", "singular": "cuenta1", "plural": "cuentas", "gender": "f"},
        {"key": "custom", "singular": "a" * 25, "plural": "cuentas", "gender": "f"},
        {"key": "custom", "singular": "<b>", "plural": "cuentas", "gender": "f"},
        {"key": "custom", "singular": "cuenta", "plural": "cuentas", "gender": "x"},
        {"key": "team", "singular": "equipo"},  # a preset has its own words
        {"key": "tribe"},
    ],
)
def test_bad_terms_are_refused(ws, term):
    assert settings(ws, "alice", term).status_code == 422


def test_a_plain_member_may_not_change_it(ws):
    assert settings(ws, "bob", {"key": "squad"}).status_code == 403


def test_back_to_a_preset_forgets_the_custom_words(ws):
    settings(ws, "alice", CUENTA)
    assert settings(ws, "alice", {"key": "team"}).json()["project_term"]["singular"] == "equipo"


def test_create_takes_a_term(acme, v2_client):
    _, alice_h = acme["people"]["alice"]
    body = {"name": "Beta", "project_term": {"key": "service"}}
    created = v2_client.post("/api/v2/workspaces", json=body, headers=alice_h)
    assert created.status_code == 201, created.text
    assert created.json()["project_term"]["plural"] == "servicios"


def test_labels_accept_any_alphabet_letters_and_inner_spaces():
    assert is_label("aplicación") and is_label("línea de negocio") and is_label("Ñandú")
    assert not is_label("dos  espacios") and not is_label("") and not is_label("x-y")


def test_incomplete_stored_custom_falls_back_to_the_default():
    assert term_of("custom", "cuenta", None, "f").key == "project"
    assert term_of(None).singular == "proyecto"
