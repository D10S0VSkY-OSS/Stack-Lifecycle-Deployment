# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Personal MCP tokens: shown once, hashed, revocable, traded for a delegation."""

import uuid

from sqlalchemy import text

from src.assistant.infrastructure.delegation import read
from src.composition.api_v2 import PREFIX

KEY = "delegation-key-for-tests-0123456789"


def _trade(v2_client, token):
    return v2_client.post(f"{PREFIX}/mcp/delegations", headers={"Authorization": f"Bearer {token}"})


def test_a_token_is_shown_once_traded_for_its_holder_and_revoked(
    acme, v2_client, sqlite_db, monkeypatch
):
    monkeypatch.setenv("SLD_MCP_DELEGATION_KEY", KEY)
    call = acme["call"]
    made = call("alice", "POST", "/mcp-tokens", {"name": "ide"})
    assert made.status_code == 201
    token = made.json()["token"]
    assert (
        token.startswith("sldmt_") and "token" not in call("alice", "GET", "/mcp-tokens").json()[0]
    )
    stored = sqlite_db.execute(text("SELECT secret_hash FROM mcp_tokens")).scalar()
    assert token.split(".", 1)[1] not in stored
    traded = _trade(v2_client, token)
    assert traded.status_code == 200
    claims = read(KEY.encode(), traded.json()["delegation"])
    assert (
        claims["u"] == acme["people"]["alice"][0].id
        and claims["w"] == traded.json()["workspace_id"]
    )
    call(
        "alice", "POST", "/roles", {"key": "chat", "name": "chat", "permissions": ["assistant:use"]}
    )
    acme["grant"]("bob", "chat")
    assert call("bob", "DELETE", f"/mcp-tokens/{made.json()['id']}").status_code == 404  # not his
    assert call("alice", "DELETE", f"/mcp-tokens/{made.json()['id']}").status_code == 204
    assert _trade(v2_client, token).status_code == 401


def test_a_forged_or_unknown_token_is_refused(acme, v2_client, monkeypatch):
    monkeypatch.setenv("SLD_MCP_DELEGATION_KEY", KEY)
    token = acme["call"]("alice", "POST", "/mcp-tokens", {"name": "ide"}).json()["token"]
    assert _trade(v2_client, token[:-2] + "xx").status_code == 401
    assert _trade(v2_client, "sldmt_nope.nope").status_code == 401
    assert v2_client.post(f"{PREFIX}/mcp/delegations").status_code == 401


def _minted(acme, v2_client, monkeypatch):
    monkeypatch.setenv("SLD_MCP_DELEGATION_KEY", KEY)
    made = acme["call"]("alice", "POST", "/mcp-tokens", {"name": "ide"}).json()
    assert _trade(v2_client, made["token"]).status_code == 200
    return made


def test_a_token_expires_and_its_expiry_is_shown_at_mint(acme, v2_client, sqlite_db, monkeypatch):
    monkeypatch.setenv("SLD_MCP_TOKEN_DAYS", "30")
    made = _minted(acme, v2_client, monkeypatch)
    assert made["expires_at"] > made["created_at"]
    sqlite_db.execute(text("UPDATE mcp_tokens SET expires_at = '2000-01-01 00:00:00'"))
    sqlite_db.commit()
    assert _trade(v2_client, made["token"]).status_code == 401


def test_a_deactivated_user_trades_nothing(acme, v2_client, sqlite_db, monkeypatch):
    made = _minted(acme, v2_client, monkeypatch)
    alice = acme["people"]["alice"][0]
    sqlite_db.execute(text("UPDATE users SET is_active = false WHERE id = :id"), {"id": alice.id})
    sqlite_db.commit()
    assert _trade(v2_client, made["token"]).status_code == 401


def test_deactivation_and_removal_revoke_the_tokens(acme, v2_client, sqlite_db, monkeypatch):
    from src.identity.infrastructure.sql_members import SqlMembers
    from src.users.domain.users import UserUpdate
    from src.users.infrastructure.repositories import update_user

    _minted(acme, v2_client, monkeypatch)
    alice = acme["people"]["alice"][0]
    fields = dict.fromkeys(UserUpdate.model_fields) | {"is_active": False}
    update_user(sqlite_db, alice.id, UserUpdate.model_construct(**fields))
    assert sqlite_db.execute(text("SELECT revoked_at FROM mcp_tokens")).scalar() is not None
    sqlite_db.execute(text("UPDATE mcp_tokens SET revoked_at = NULL"))
    sqlite_db.commit()
    ws = sqlite_db.execute(text("SELECT workspace_id FROM mcp_tokens")).scalar()
    members = SqlMembers(sqlite_db, uuid.UUID(str(ws)))
    members.delete(members.of_user(alice.id))
    assert sqlite_db.execute(text("SELECT revoked_at FROM mcp_tokens")).scalar() is not None
