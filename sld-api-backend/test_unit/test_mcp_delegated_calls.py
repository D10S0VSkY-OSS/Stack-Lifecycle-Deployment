# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The API takes sld-mcp's calls: workspace credential AND user delegation, read only."""

import uuid

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from src.assistant.infrastructure import workspace_credentials as wc
from src.assistant.infrastructure.delegation import mint
from src.shared.security import deps
from src.tenancy.infrastructure.v1_scope import expect_workspace

KEY = b"delegation-key-for-tests-0123456789"


@pytest.fixture
def mcp_world(acme, sqlite_sessions, sqlite_db, make_user, monkeypatch):
    monkeypatch.setenv("SLD_MCP_DELEGATION_KEY", KEY.decode())
    app = FastAPI()

    def _db():
        db = sqlite_sessions()
        expect_workspace(db)  # as deps.get_db: nothing tenant until the caller is known
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[deps.get_db] = _db

    def whoami(user=Depends(deps.get_current_active_user), db=Depends(deps.get_db)):
        return {"user": user.username}

    app.add_api_route("/api/v1/stacks/", whoami, methods=["GET", "POST"])
    app.add_api_route("/api/v1/deployments/{deploy_id}/plan", whoami, methods=["GET"])
    app.add_api_route("/api/v1/dashboards/data", whoami, methods=["POST"])
    alice = acme["people"]["alice"][0]
    workspace_id = uuid.UUID(acme["call"]("alice", "GET", "").json()["id"])
    credential = wc.bearer(sqlite_db.connection(), workspace_id)
    dave, _ = make_user("dave")
    return TestClient(app), credential, workspace_id, alice, dave


def _headers(credential, delegation):
    return {"Authorization": f"Bearer {credential}", "X-SLD-User": delegation}


def test_both_halves_read_as_the_delegated_user(mcp_world):
    client, credential, ws, alice, _ = mcp_world
    headers = _headers(credential, mint(KEY, alice.id, ws, None))
    answer = client.get("/api/v1/stacks/", headers=headers)
    assert answer.status_code == 200 and answer.json() == {"user": "alice"}
    assert client.post("/api/v1/dashboards/data", headers=headers).status_code == 200


def test_a_delegated_call_reaches_only_listed_side_effect_free_reads(mcp_world):
    client, credential, ws, alice, _ = mcp_world
    headers = _headers(credential, mint(KEY, alice.id, ws, None))
    assert client.post("/api/v1/stacks/", headers=headers).status_code == 403
    assert client.get("/api/v1/deployments/7/plan", headers=headers).status_code == 403


def test_either_half_alone_or_mismatched_is_refused(mcp_world):
    client, credential, ws, alice, _ = mcp_world
    other = mint(KEY, alice.id, uuid.uuid4(), None)
    forged = mint(b"not-the-key", alice.id, ws, None)
    for headers in (
        {"Authorization": f"Bearer {credential}"},
        _headers(credential, other),
        _headers(credential, forged),
        _headers("sldak_nope.nope", mint(KEY, alice.id, ws, None)),
    ):
        assert client.get("/api/v1/stacks/", headers=headers).status_code == 401


def test_a_delegation_for_a_non_member_finds_no_workspace(mcp_world):
    client, credential, ws, _, dave = mcp_world
    headers = _headers(credential, mint(KEY, dave.id, ws, None))
    assert client.get("/api/v1/stacks/", headers=headers).status_code == 404


def test_a_personal_mcp_token_reads_for_its_own_holder_only(mcp_world, sqlite_db, acme):
    from src.assistant.infrastructure import mcp_tokens

    client, _, ws, alice, _ = mcp_world
    bob = acme["people"]["bob"][0]
    _, token = mcp_tokens.issue(sqlite_db.connection(), ws, alice.id, "ide")
    sqlite_db.commit()
    own = _headers(token, mint(KEY, alice.id, ws, None))
    assert client.get("/api/v1/stacks/", headers=own).json() == {"user": "alice"}
    borrowed = _headers(token, mint(KEY, bob.id, ws, None))  # someone else's delegation
    assert client.get("/api/v1/stacks/", headers=borrowed).status_code == 401
