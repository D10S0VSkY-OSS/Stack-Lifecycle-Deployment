# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Per-workspace assistant credential and the user delegation MCP reads."""

import hashlib
import importlib.util
import uuid
from pathlib import Path

from sqlalchemy import text

from src.assistant.infrastructure import workspace_credentials as wc
from src.assistant.infrastructure.delegation import mint

MCP = Path(__file__).resolve().parents[2] / "sld-mcp" / "tenant_scope.py"


def _workspace(conn) -> uuid.UUID:
    ws = uuid.uuid4()
    conn.execute(
        text(
            "INSERT INTO workspaces (id, slug, name, status, created_at)"
            " VALUES (:id, :s, :s, 'active', CURRENT_TIMESTAMP)"
        ),
        {"id": ws.hex if conn.dialect.name == "sqlite" else ws, "s": ws.hex[:8]},
    )
    return ws


def test_issue_stores_only_a_hash_and_rotation_retires_the_old_secret(sqlite_engine):
    with sqlite_engine.begin() as conn:
        ws = _workspace(conn)
        first = wc.issue(conn, ws)
        assert wc.bearer(conn, ws) == first
        row = conn.execute(
            text("SELECT secret_hash, sealed_secret FROM assistant_credentials")
        ).one()
        secret = first.split(".", 1)[1]
        assert row.secret_hash == hashlib.sha256(secret.encode()).hexdigest()
        assert secret not in row.sealed_secret
        second = wc.issue(conn, ws)
        assert second != first and wc.bearer(conn, ws) == second
        wc.ensure(conn, ws)  # already has one: unchanged
        assert wc.bearer(conn, ws) == second


def test_the_api_delegation_is_what_mcp_accepts():
    spec = importlib.util.spec_from_file_location("mcp_tenant_scope", MCP)
    scope = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scope)
    ws = uuid.uuid4()
    token = mint(b"k", 7, ws, {uuid.UUID(int=1)})
    claims = scope.read_delegation(b"k", token)
    caller = scope.caller_of(str(ws), claims)
    assert caller.user_id == 7 and caller.projects == frozenset({str(uuid.UUID(int=1))})
    assert scope.read_delegation(b"other", token) is None
    assert scope.caller_of(str(uuid.uuid4()), claims) is None  # another workspace's credential
    assert (
        scope.caller_of(str(ws), scope.read_delegation(b"k", mint(b"k", 7, ws, None))).projects
        is None
    )


def test_environment_places_travel_to_mcp_and_whole_projects_stay_in_p():
    spec = importlib.util.spec_from_file_location("mcp_tenant_scope", MCP)
    scope = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scope)
    ws, project, dev, pro = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    places = {(project, dev), (None, pro), (project, None)}
    token = mint(b"k", 7, ws, set(), places)
    caller = scope.caller_of(str(ws), scope.read_delegation(b"k", token))
    assert caller.projects == frozenset()
    assert caller.environments == {(str(project), str(dev)), (None, str(pro))}
    clause, params = scope.place_clause(caller, "", postgres=False)
    assert clause.startswith("workspace_id = :ws AND (") and "environment_id" in clause
    assert set(params.values()) >= {str(project), str(dev), str(pro)}
