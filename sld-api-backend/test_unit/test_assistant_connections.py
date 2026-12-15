# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A person's model connection: its rules, its sealed storage and its API."""

import json
import logging

import pytest
from sqlalchemy import text

from src.assistant.domain.connection import ConnectionKind, new_connection
from src.assistant.domain.model import utc_now
from src.assistant.infrastructure import gateway_host
from src.assistant.infrastructure.sql_connections import SqlConnections
from src.composition.api_v2 import PREFIX
from src.integrations.infrastructure import safe_http
from src.shared_kernel.domain.errors import ValidationFailedError

PATH = "/assistant/connection"
SECRET = "sk-ant-never-shown"
SESSION = json.dumps(
    {"tokens": {"id_token": "i", "access_token": "a", "refresh_token": "rt"}, "last_refresh": "x"}
)
KIND = ConnectionKind


def _new(kind=KIND.ANTHROPIC_API, secret=SECRET, model=None, base_url=None, user_id=1):
    return new_connection(user_id, kind, secret, model, base_url, utc_now())


@pytest.mark.parametrize(
    "fields",
    [
        {"secret": ""},
        {"secret": "two words"},
        {"secret": "line\nbreak"},
        {"model": "--dangerous"},
        {"base_url": "https://elsewhere.example.com"},
        {"kind": KIND.ANTHROPIC_GATEWAY, "base_url": "https://llm.example.com"},
        {"kind": KIND.ANTHROPIC_GATEWAY, "model": "m"},
        *(
            {"kind": KIND.ANTHROPIC_GATEWAY, "model": "m", "base_url": url}
            for url in (
                "ftp://llm.example.com",
                "https://user:pw@llm.example.com",
                "https://llm.example.com/?key=1",
                "https://llm.example.com:port",
                "https://",
            )
        ),
        {"kind": KIND.CODEX_SUBSCRIPTION},
        {"kind": KIND.CODEX_SUBSCRIPTION, "secret": '{"OPENAI_API_KEY": "sk-x", "tokens": null}'},
    ],
)
def test_what_cannot_work_is_refused_without_echoing_the_secret(fields):
    with pytest.raises(ValidationFailedError) as refused:
        _new(**fields)
    assert "sk-" not in str(refused.value) and "pw" not in str(refused.value)


def test_the_secret_stays_out_of_representations():
    assert SECRET not in repr(_new())


def test_a_gateway_url_is_kept_without_its_trailing_slash():
    kept = _new(KIND.ANTHROPIC_GATEWAY, model="m", base_url="https://llm.example.com/proxy/")
    assert kept.base_url == "https://llm.example.com/proxy"


def test_storage_is_sealed_and_one_per_person(sqlite_db):
    store = SqlConnections(sqlite_db)
    store.save(_new())
    store.save(_new(KIND.OPENAI_API, "sk-second"))
    store.save(_new(secret="sk-theirs", user_id=2))
    assert store.get(1).secret == "sk-second" and store.get(2).secret == "sk-theirs"
    sealed = sqlite_db.execute(text("SELECT sealed_secret FROM assistant_model_connections"))
    assert not any("sk-" in value for value in sealed.scalars())
    store.delete(1)
    assert store.get(1) is None and store.get(2) is not None


def test_a_renewal_never_undoes_what_the_person_did_meanwhile(sqlite_db):
    store, used = SqlConnections(sqlite_db), _new(KIND.CODEX_SUBSCRIPTION, SESSION)
    newer = json.loads(SESSION) | {"last_refresh": "2026-12-15T10:00:00Z"}
    fresh = used.renewed(json.dumps(newer), utc_now())
    store.save(used)
    assert store.swap(used, fresh) and store.get(1).secret == fresh.secret
    assert not store.swap(used, fresh)  # replaced
    store.delete(1)
    assert not store.swap(fresh, used) and store.get(1) is None  # deleted


def test_a_connection_sealed_with_another_vault_key_reads_as_none(sqlite_db):
    store = SqlConnections(sqlite_db)
    store.save(_new())
    sqlite_db.execute(text("UPDATE assistant_model_connections SET sealed_secret = 'other'"))
    sqlite_db.commit()
    sqlite_db.expire_all()
    assert store.get(1) is None


@pytest.fixture
def resolves(monkeypatch):
    """Every host resolves to the given address."""

    def to(address):
        infos = [(2, 1, 6, "", (address, 443))]
        monkeypatch.setattr(safe_http.socket, "getaddrinfo", lambda *a, **k: infos)

    return to


def test_a_gateway_is_public_https_unless_the_operator_lists_it(monkeypatch, resolves):
    resolves("93.184.216.34")
    gateway_host.check_gateway("https://llm.example.com")
    with pytest.raises(ValidationFailedError):
        gateway_host.check_gateway("http://llm.example.com")
    resolves("10.0.0.5")
    with pytest.raises(ValidationFailedError) as refused:
        gateway_host.check_gateway("https://llm.example.com")
    assert refused.value.code == "GATEWAY_NOT_ALLOWED"
    monkeypatch.setattr(
        gateway_host.settings, "ASSISTANT_GATEWAY_ALLOWLIST", ["litellm:4000", "llm.internal"]
    )
    gateway_host.check_gateway("http://litellm:4000/v1")
    gateway_host.check_gateway("https://LLM.internal")
    with pytest.raises(ValidationFailedError):
        gateway_host.check_gateway("http://litellm:5000")


def test_the_api_says_what_is_connected_and_never_the_secret(acme, caplog):
    caplog.set_level(logging.DEBUG)
    call = acme["call"]
    empty = {"configured": False, "kind": None, "model": None, "base_url": None}
    assert call("alice", "GET", PATH).json() == empty | {"updated_at": None}
    body = {"kind": "claude_subscription", "secret": SECRET, "model": "opus"}
    answers = [call("alice", "PUT", PATH, body), call("alice", "GET", PATH)]
    for answer in answers:
        assert answer.status_code == 200 and SECRET not in answer.text
        found = answer.json()
        assert set(found) == {"configured", "kind", "model", "base_url", "updated_at"}
        assert found["configured"] and found["kind"] == "claude_subscription"
    assert call("bob", "GET", PATH).json()["configured"] is False  # a colleague
    assert call("bob", "DELETE", PATH).status_code == 204
    assert call("alice", "GET", PATH).json()["configured"] is True
    refused = [
        call("alice", "PUT", PATH, body | {"model": "--x"}),
        call("alice", "PUT", PATH, body | {"kind": "unknown"}),
        call("alice", "PUT", PATH, body | {"secret": SECRET + " x"}),
    ]
    assert all(r.status_code == 422 and SECRET not in r.text for r in refused)
    assert call("alice", "DELETE", PATH).status_code == 204
    assert call("alice", "GET", PATH).json()["configured"] is False
    assert SECRET not in caplog.text


def test_the_model_changes_without_the_secret_but_the_destination_does_not(acme, resolves):
    resolves("93.184.216.34")
    call = acme["call"]
    body = {"kind": "anthropic_gateway", "model": "a", "base_url": "https://llm.example.com"}
    assert call("alice", "PUT", PATH, body).status_code == 422  # nothing saved to keep
    assert call("alice", "PUT", PATH, body | {"secret": SECRET}).status_code == 200
    changed = call("alice", "PUT", PATH, body | {"model": "b"})
    assert changed.status_code == 200 and changed.json()["model"] == "b"
    for moved in ({"base_url": "https://evil.example.com"}, {"kind": "anthropic_api"}):
        fields = body | moved
        if fields["kind"] == "anthropic_api":
            fields.pop("base_url")
        assert call("alice", "PUT", PATH, fields).status_code == 422


def test_a_private_gateway_is_refused_by_the_api(acme, resolves):
    resolves("169.254.169.254")
    body = {"kind": "anthropic_gateway", "model": "a", "base_url": "https://meta.example.com"}
    refused = acme["call"]("alice", "PUT", PATH, body | {"secret": SECRET})
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "GATEWAY_NOT_ALLOWED"


def test_anonymous_callers_and_strangers_are_refused(acme, v2_client, make_user):
    url = f"{PREFIX}/workspaces/acme{PATH}"
    assert v2_client.get(url).status_code == 401
    _, headers = make_user("mallory")
    assert v2_client.get(url, headers=headers).status_code == 404
