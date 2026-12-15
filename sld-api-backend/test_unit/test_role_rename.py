# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Retired v1 role keys: the alias table, the bootstrap step and old clients."""

import json

import pytest
from sqlalchemy import text

from config.database import Base
from src.identity.domain.legacy_roles import RETIRED_ROLE_KEYS, canonical_roles
from src.identity.infrastructure.role_rename import retire_legacy_role_keys
from src.tenancy.infrastructure.bootstrap import tenancy_bootstrap
from src.users.infrastructure.models import User
from test_unit.legacy_schema import legacy_user, old_schema

OLD_CATALOGUE = [
    {"key": "yoda", "label": "Infrastructure", "capabilities": ["admin"], "builtin": True},
    {"key": "darth_vader", "label": "DevOps", "capabilities": ["read"], "builtin": True},
    {"key": "stormtrooper", "label": "Mine", "capabilities": ["read"], "builtin": True},
    {"key": "R2-D2", "label": "Application", "capabilities": ["read"], "builtin": True},
    {"key": "auditor", "label": "Cybersecurity", "capabilities": ["read"], "builtin": True},
    {"key": "admin", "label": "Ops", "capabilities": ["read"], "builtin": False},
]


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("yoda", "owner"),
        ("darth_vader", "admin"),
        ("stormtrooper", "developer"),
        ("R2-D2", "service"),
        ("grogu", "viewer"),
    ],
)
def test_each_retired_key_maps_and_is_logged(old, new, caplog):
    assert RETIRED_ROLE_KEYS[old] == new
    assert canonical_roles([old, new, "auditor"]) == [new, "auditor"]
    assert "retired v1 role key" in caplog.text


def test_a_v1_payload_with_retired_keys_is_stored_with_todays(sqlite_engine):
    from src.identity.infrastructure.role_rollout import stored_role_keys

    with sqlite_engine.connect() as conn:  # migrated: no bootstrap held the data back
        assert stored_role_keys(conn, ["yoda", "R2-D2"]) == ["owner", "service"]


def _rows(engine, sql):
    with engine.connect() as conn:
        return conn.execute(text(sql)).all()


def _roles(engine):
    rows = _rows(engine, "SELECT username, role FROM users ORDER BY id")
    return {name: json.loads(r) if isinstance(r, str) else r for name, r in rows}


@pytest.fixture
def migrate(monkeypatch):
    """Rollout phase 2: the operator confirmed no older replica serves writes."""
    from config.api import settings

    monkeypatch.setattr(settings, "ROLE_KEYS_MIGRATE", True)


def test_an_existing_install_waits_for_the_operator(blank, monkeypatch):
    from src.identity.infrastructure.role_rollout import MIGRATION_STEP, stored_role_keys

    old = old_schema(blank)
    with blank.begin() as conn:
        conn.execute(old.tables["roles"].insert(), OLD_CATALOGUE)
        conn.execute(old.tables["users"].insert(), [legacy_user(1, "boss", ["yoda"], ["*"])])
    assert MIGRATION_STEP not in tenancy_bootstrap(blank)
    assert tenancy_bootstrap(blank) == []  # still waiting, nothing else pending
    assert _roles(blank) == {"boss": ["yoda"]}
    with blank.begin() as conn:  # phase 1 writes what the previous release reads
        assert stored_role_keys(conn, ["owner", "admin", "finops"]) == [
            "yoda",
            "admin",  # a custom role of that name exists: it stays itself
            "finops",
        ]
    owners = _rows(blank, "SELECT user_id FROM workspace_members WHERE is_owner = true")
    assert [u for (u,) in owners] == [1]
    from config.api import settings

    monkeypatch.setattr(settings, "ROLE_KEYS_MIGRATE", True)
    assert tenancy_bootstrap(blank) == [MIGRATION_STEP]
    assert _roles(blank) == {"boss": ["owner"]}


def test_the_step_rewrites_users_and_catalogue_and_runs_twice(blank, migrate):
    old = old_schema(blank)
    with blank.begin() as conn:
        conn.execute(old.tables["roles"].insert(), OLD_CATALOGUE)
        conn.execute(
            old.tables["users"].insert(),
            [
                legacy_user(1, "boss", ["yoda"], ["*"]),
                legacy_user(2, "ops", ["darth_vader", "admin"], ["squad1"]),
                legacy_user(3, "dev", ["stormtrooper", "R2-D2"], ["squad1"]),
                legacy_user(4, "ro", ["grogu"], ["squad1"]),
            ],
        )
    Base.metadata.create_all(blank)  # as the bootstrap does before any step
    for _ in range(2):
        with blank.begin() as conn:
            retire_legacy_role_keys(conn)
    assert _roles(blank) == {
        "boss": ["owner"],
        "ops": ["admin", "admin_custom"],  # the custom `admin` keeps its holders
        "dev": ["developer", "service"],
        "ro": ["viewer"],
    }
    catalogue = dict(_rows(blank, "SELECT key, label FROM roles"))
    assert catalogue == {
        "owner": "Owner",
        "admin": "Administrator",
        "developer": "Mine",  # an admin's own label stays
        "service": "Service account",
        "auditor": "Auditor",
        "admin_custom": "Ops",
    }


def test_an_old_install_boots_twice_and_keeps_its_owner(blank, migrate):
    old = old_schema(blank)
    with blank.begin() as conn:
        conn.execute(old.tables["roles"].insert(), OLD_CATALOGUE)
        conn.execute(
            old.tables["users"].insert(),
            [
                legacy_user(1, "boss", ["yoda"], ["*"]),
                legacy_user(2, "ops", ["admin"], ["squad1"]),
            ],
        )
    assert "p10_01_professional_role_keys" in tenancy_bootstrap(blank)
    assert tenancy_bootstrap(blank) == []
    owners = _rows(
        blank,
        "SELECT u.username FROM workspace_members m JOIN users u ON u.id = m.user_id"
        " WHERE m.is_owner = true",
    )
    assert [n for (n,) in owners] == ["boss"]
    keys = {k for (k,) in _rows(blank, "SELECT key FROM workspace_roles")}
    assert "v1-admin_custom" in keys and "v1-admin" not in keys


def test_a_custom_role_named_like_a_builtin_never_acts_as_one():
    from src.identity.domain.legacy_roles import legacy_grant
    from src.tenancy.domain.workspace import is_legacy_owner

    custom = {"owner", "admin"}
    grant = legacy_grant(["owner", "admin"], ["squad1"], custom)
    assert not grant.is_owner
    assert set(grant.bindings) == {("v1-owner", "squad1"), ("v1-admin", "squad1")}
    assert not is_legacy_owner(["owner"], set(), custom)
    assert is_legacy_owner(["yoda"], set(), custom)  # the retired key is still the flag
    assert legacy_grant(["yoda", "darth_vader"], ["squad1"], custom).is_owner
    assert ("devops", "squad1") in legacy_grant(["darth_vader"], ["squad1"], custom).bindings


def test_a_viewer_reads_its_squad_only_and_writes_nothing(sqlite_db):
    from src.composition.v1_workspace import default_workspace, house_newcomer
    from src.identity.domain.permissions import READS
    from src.identity.domain.scope import request_scope
    from src.identity.infrastructure.authz.policy import load_policy
    from src.tenancy.infrastructure.legacy_rows import ensure_project

    workspace = default_workspace(sqlite_db)
    eye = _user("eye", ["viewer"], ["squad1"])
    sqlite_db.add(eye)
    sqlite_db.commit()
    house_newcomer(sqlite_db, eye.id)  # joins default with its legacy grant
    conn = sqlite_db.connection()
    mine, theirs = (ensure_project(conn, workspace, s) for s in ("squad1", "squad2"))
    policy = load_policy(sqlite_db, workspace)
    assert eye.id in policy.vetoed and "viewer" in policy.role_keys[eye.id]
    allowed = {p for p in READS if policy.allows(eye.id, request_scope(workspace, mine), p)}
    assert allowed == set(READS)
    assert not any(policy.allows(eye.id, request_scope(workspace, theirs), p) for p in READS)
    assert not any(policy.allows(eye.id, request_scope(workspace), p) for p in READS)


def _user(name, roles, squads) -> User:
    return User(
        username=name,
        fullname=name,
        email=f"{name}@example.com",
        password="x",
        role=list(roles),
        squad=list(squads),
        is_active=True,
    )
