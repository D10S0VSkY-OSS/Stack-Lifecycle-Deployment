# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Squads become projects (bootstrap steps 5-8 and 10) on an install from before tenancy."""

import json
import uuid

import pytest
from sqlalchemy import inspect, text

from src.shared_kernel.infrastructure.tenant import TENANT_TABLES
from src.tenancy.infrastructure.bootstrap import tenancy_bootstrap
from test_unit.legacy_schema import legacy_user, old_schema, scalar

SQUADS = {"squad1", "Team A", "team-a", "solo", "sched-only", "logs-squad", "cloud"}


def _seed(engine):
    old = old_schema(engine)
    rows = {
        "roles": [{"key": "boss", "label": "Boss", "capabilities": ["admin"], "builtin": False}],
        "users": [
            legacy_user(1, "old", ["yoda"], ["squad1"]),
            legacy_user(2, "dev", ["stormtrooper"], ["Team A", "team-a"]),
            legacy_user(3, "new", ["pending"], []),
            legacy_user(4, "solo", ["stormtrooper"], "solo"),  # bare string, not a list
            legacy_user(5, "chief", ["boss"], ["*"]),
        ],
        "stacks": [
            {"id": 1, "stack_name": "net", "squad_access": ["*"], "color": "#000000"},
            {"id": 2, "stack_name": "app", "squad_access": ["Team A"], "color": "#000000"},
        ],
        "deployments": [
            {
                "id": 1,
                "stack_name": "net",
                "squad": "squad1",
                "environment": "dev",
                "name": "vpc",
                "username": "old",
            },
            {
                "id": 2,
                "stack_name": "app",
                "squad": "Team A",
                "environment": "prod",
                "name": "api",
                "username": "dev",
            },
        ],
        "tasks": [{"task_id": "t1", "username": "old", "squad": "squad1", "action": "apply"}],
        "schedules": [{"squad": "sched-only", "action": "plan", "cron": "* * * * *"}],
        "activity_logs": [{"username": "old", "squad": ["logs-squad", "*"], "action": "x"}],
        "aws_provider": [{"squad": "cloud", "environment": "stage"}],
    }
    with engine.begin() as conn:
        for table, values in rows.items():
            conn.execute(old.tables[table].insert(), values)


def _rows(engine, sql):
    with engine.connect() as conn:
        return conn.execute(text(sql)).all()


@pytest.fixture
def migrated(blank):
    _seed(blank)
    tenancy_bootstrap(blank)
    return blank


def test_every_squad_becomes_one_project_with_a_unique_slug(migrated):
    projects = dict(_rows(migrated, "SELECT legacy_squad, slug FROM projects"))
    assert set(projects) == SQUADS
    assert len(set(projects.values())) == len(SQUADS)
    assert projects["squad1"] == "squad1"
    assert {projects["Team A"], projects["team-a"]} - {"team-a"}, "collision got a suffix"
    envs = _rows(migrated, "SELECT legacy_name, project_id FROM environments")
    assert sorted(envs) == [("dev", None), ("prod", None), ("stage", None)]


def test_rows_get_workspace_project_environment_and_their_old_state_key(migrated):
    default = scalar(migrated, "SELECT id FROM workspaces WHERE slug = 'default'")
    for table in TENANT_TABLES:
        assert not scalar(migrated, f"SELECT count(*) FROM {table} WHERE workspace_id IS NULL")
    deployments = _rows(
        migrated,
        "SELECT d.state_key, p.legacy_squad, e.legacy_name FROM deployments d"
        " JOIN projects p ON p.id = d.project_id JOIN environments e ON e.id = d.environment_id"
        " ORDER BY d.id",
    )
    assert deployments == [
        ("net-squad1-dev-vpc", "squad1", "dev"),
        ("app-Team A-prod-api", "Team A", "prod"),
    ]
    assert scalar(migrated, "SELECT count(*) FROM tasks WHERE project_id IS NULL") == 0
    team_a = scalar(migrated, "SELECT id FROM projects WHERE legacy_squad = 'Team A'")
    stacks = dict(_rows(migrated, "SELECT stack_name, project_ids FROM stacks"))
    parsed = {k: v if isinstance(v, list) else json.loads(v) for k, v in stacks.items()}
    assert parsed == {"net": [], "app": [str(uuid.UUID(str(team_a)))]}
    assert default is not None
    account = scalar(migrated, "SELECT workspace_id FROM aws_provider")
    assert str(uuid.UUID(str(account))) == str(uuid.UUID(str(default)))  # step p3_05


def test_users_join_default_and_only_admins_own_it(migrated):
    members = _rows(
        migrated,
        "SELECT u.username, m.is_owner FROM workspace_members m"
        " JOIN users u ON u.id = m.user_id ORDER BY u.id",
    )
    assert [(name, bool(owner)) for name, owner in members] == [
        ("old", True),
        ("dev", False),
        ("solo", False),
        # P3 (security review): a custom `admin` role no longer makes owners; only yoda.
        ("chief", False),
    ]


def test_members_get_one_binding_per_role_and_squad(migrated):
    """Step p3_04: system roles per v1 key, custom roles under v1-, one binding per squad."""
    bindings = _rows(
        migrated,
        "SELECT u.username, r.key, p.legacy_squad FROM role_bindings b"
        " JOIN workspace_members m ON m.id = b.member_id JOIN users u ON u.id = m.user_id"
        " JOIN workspace_roles r ON r.id = b.role_id LEFT JOIN projects p ON p.id = b.project_id",
    )
    assert sorted(bindings, key=str) == sorted(
        [
            ("chief", "v1-boss", None),  # squad "*": every project
            ("chief", "v1.master", None),  # admin capability: v1 master, not owner
            ("dev", "developer", "Team A"),
            ("dev", "developer", "team-a"),
            ("solo", "developer", "solo"),
        ],
        key=str,
    )
    system = _rows(migrated, "SELECT key FROM workspace_roles WHERE is_system = true")
    assert {k for (k,) in system} == {
        "devops",
        "developer",
        "service",
        "auditor",
        "finops",
        "viewer",
        "v1.master",
    }
    boss = scalar(migrated, "SELECT permissions FROM workspace_roles WHERE key = 'v1-boss'")
    assert (json.loads(boss) if isinstance(boss, str) else boss) == []  # admin grants nothing


def test_second_run_changes_nothing(migrated):
    counts = {t: scalar(migrated, f"SELECT count(*) FROM {t}") for t in TENANT_TABLES}
    members = scalar(migrated, "SELECT count(*) FROM workspace_members")
    access = [
        scalar(migrated, f"SELECT count(*) FROM {t}") for t in ("workspace_roles", "role_bindings")
    ]
    assert tenancy_bootstrap(migrated) == []
    assert [
        scalar(migrated, f"SELECT count(*) FROM {t}") for t in ("workspace_roles", "role_bindings")
    ] == access
    assert {t: scalar(migrated, f"SELECT count(*) FROM {t}") for t in TENANT_TABLES} == counts
    assert scalar(migrated, "SELECT count(*) FROM workspace_members") == members


def test_postgres_requires_the_workspace_with_a_foreign_key(migrated):
    if migrated.dialect.name != "postgresql":
        pytest.skip("SQLite cannot alter a column to NOT NULL")
    inspector = inspect(migrated)
    for table in TENANT_TABLES:
        column = next(c for c in inspector.get_columns(table) if c["name"] == "workspace_id")
        assert column["nullable"] is False, table
        keys = inspector.get_foreign_keys(table)
        assert any(k["referred_table"] == "workspaces" for k in keys), table


def test_an_install_without_yoda_keeps_the_owners_p2_named(blank):
    """Only a custom admin role was ever master: P3 must not leave default ownerless."""
    old = old_schema(blank)
    with blank.begin() as conn:
        conn.execute(
            old.tables["roles"].insert(),
            [{"key": "boss", "label": "Boss", "capabilities": ["admin"], "builtin": False}],
        )
        conn.execute(
            old.tables["users"].insert(),
            [
                legacy_user(1, "chief", ["boss"], ["*"]),
                legacy_user(2, "dev", ["stormtrooper"], ["squad1"]),
            ],
        )
    tenancy_bootstrap(blank)
    owners = _rows(
        blank,
        "SELECT u.username FROM workspace_members m JOIN users u ON u.id = m.user_id"
        " WHERE m.is_owner = true",
    )
    assert [name for (name,) in owners] == ["chief"]
