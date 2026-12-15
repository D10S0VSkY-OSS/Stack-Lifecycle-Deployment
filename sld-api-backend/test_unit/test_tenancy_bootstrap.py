# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""tenancy_bootstrap on SQLite always, and on a real Postgres when SLD_TEST_PG_URL is set.

The Postgres URL must point at a throwaway container on 127.0.0.1 port 55432 or 55433:
the test wipes its public schema.
"""

import pytest
from sqlalchemy import create_engine, inspect

from config.database import Base
from src.composition import (
    models as _every_table,  # noqa: F401  # registers every table, run alone or in the suite
)
from src.shared_kernel.infrastructure.tenant import TENANT_TABLES
from src.tenancy.infrastructure import bootstrap
from src.tenancy.infrastructure.bootstrap import STEPS, TenancyBootstrapError, tenancy_bootstrap
from test_unit.legacy_schema import legacy_user, old_schema, scalar


def test_fresh_database_gets_no_default_workspace_and_is_idempotent(engine):
    assert tenancy_bootstrap(engine) == [name for name, _ in STEPS]
    assert tenancy_bootstrap(engine) == []
    assert scalar(engine, "SELECT count(*) FROM workspaces") == 0
    assert scalar(engine, "SELECT count(*) FROM schema_steps") == len(STEPS)


def test_existing_install_gets_columns_and_one_default_workspace(blank):
    old = old_schema(blank)
    with blank.begin() as conn:
        conn.execute(old.tables["users"].insert(), [legacy_user(1, "old", ["owner"], ["squad1"])])
    tenancy_bootstrap(blank)
    first = scalar(blank, "SELECT id FROM workspaces WHERE slug = 'default'")
    assert tenancy_bootstrap(blank) == []
    assert scalar(blank, "SELECT id FROM workspaces WHERE slug = 'default'") == first
    assert scalar(blank, "SELECT count(*) FROM workspaces") == 1
    assert scalar(blank, "SELECT count(*) FROM users") == 1
    inspector = inspect(blank)
    for table in TENANT_TABLES:
        assert "workspace_id" in {c["name"] for c in inspector.get_columns(table)}, table


def test_default_is_pinned_by_id_and_a_user_made_default_never_is(engine):
    from sqlalchemy import text

    from src.tenancy.infrastructure.legacy_rows import default_workspace_id, pin_legacy_default

    tenancy_bootstrap(engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO workspaces (id, slug, name, status, created_by, created_at)"
                " VALUES ('00000000000000000000000000000001', 'default', 'Mine', 'active', 7,"
                " CURRENT_TIMESTAMP)"
            )
        )
        pin_legacy_default(conn)  # made by a user through v2: not v1's tenant
        assert default_workspace_id(conn) is None
        conn.execute(text("UPDATE workspaces SET created_by = NULL"))
        pin_legacy_default(conn)  # made by an older bootstrap or v1: pinned once
        assert default_workspace_id(conn) is not None


def test_a_failing_step_stops_with_its_name_and_is_not_marked(engine, monkeypatch):
    def broken(_conn):
        raise ValueError("boom")

    monkeypatch.setattr(bootstrap, "STEPS", (*STEPS, ("p1_99_broken", broken)))
    with pytest.raises(TenancyBootstrapError, match="p1_99_broken"):
        tenancy_bootstrap(engine)
    if engine.dialect.name == "postgresql":  # one transaction: nothing stays
        assert not inspect(engine).has_table("schema_steps")
    monkeypatch.setattr(bootstrap, "STEPS", STEPS)
    assert tenancy_bootstrap(engine) == [name for name, _ in STEPS]


def test_other_engines_are_refused():
    with pytest.raises(TenancyBootstrapError, match="PostgreSQL"):
        tenancy_bootstrap(create_engine("mysql+pymysql://u:p@localhost/db"))


GLOBAL_TABLES = {
    "users",
    "sso_identities",  # belongs to a user, read before any workspace is known
    "user_avatars",  # belongs to a user; co-members read it through their membership
    "cli_grants",  # a terminal sign-in, read by its code before any workspace is known
    "app_settings",
    "roles",
    "celery_taskmeta",
    "workspaces",
    "workspace_members",
    # Born with their workspace (NOT NULL FK); read to decide access or by token hash,
    # before a workspace is known, never through the v1 session scope.
    "workspace_roles",
    "role_bindings",
    "invitations",
    "workspace_branding",
    "workspace_pins",
    "assistant_credentials",  # looked up by key id before a workspace is known  # platform pins (v1's default), read before any workspace is known
    "mcp_tokens",  # looked up by key id before a workspace is known
    # Belongs to a user, one per person in every workspace; read only by that person.
    "assistant_model_connections",
}


def test_every_table_is_classified_and_tenant_tables_carry_workspace_id(sqlite_engine):
    tables = Base.metadata.tables
    assert set(tables) == GLOBAL_TABLES | set(TENANT_TABLES), "classify the new table"
    for name in TENANT_TABLES:
        assert "workspace_id" in tables[name].c, name


def test_names_become_unique_per_workspace_on_an_old_install(blank):
    if blank.dialect.name != "postgresql":
        pytest.skip("SQLite cannot drop constraints; create_all gives it the new ones")
    from src.tenancy.infrastructure.unique_swaps import BUDGET_UNIQUE, UNIQUES

    old = old_schema(blank)
    with blank.begin() as conn:
        conn.execute(old.tables["users"].insert(), [legacy_user(1, "old", ["owner"], ["squad1"])])
    tenancy_bootstrap(blank)
    inspector = inspect(blank)
    for table, (old_columns, name, new_columns) in (UNIQUES | {"budgets": BUDGET_UNIQUE}).items():
        found = {u["name"]: u["column_names"] for u in inspector.get_unique_constraints(table)}
        assert found.get(name) == new_columns, table
        assert old_columns not in found.values(), table
    fks = inspector.get_foreign_keys("deployments")
    assert [fk["constrained_columns"] for fk in fks if fk["referred_table"] == "stacks"] == [
        ["workspace_id", "stack_name"]
    ]


def test_old_workspaces_get_the_project_term_once_and_say_project(blank):
    from sqlalchemy import text

    from src.tenancy.infrastructure.settings_migration import add_project_term_columns

    with blank.begin() as conn:
        conn.execute(text("CREATE TABLE workspaces (id VARCHAR(36) PRIMARY KEY, slug VARCHAR(40))"))
        conn.execute(text("INSERT INTO workspaces VALUES ('w1', 'old')"))
        add_project_term_columns(conn)
        add_project_term_columns(conn)  # idempotent
    assert scalar(blank, "SELECT project_term FROM workspaces") == "project"
    assert scalar(blank, "SELECT project_term_singular FROM workspaces") is None


def test_p11_03_adds_nullable_language_columns_once(blank):
    from sqlalchemy import text

    from src.tenancy.infrastructure.settings_migration import add_locale_columns

    with blank.begin() as conn:
        conn.execute(text("CREATE TABLE workspaces (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
        conn.execute(text("INSERT INTO workspaces VALUES ('w1')"))
        conn.execute(text("INSERT INTO users VALUES (1)"))
        add_locale_columns(conn)
        add_locale_columns(conn)  # idempotent
    assert scalar(blank, "SELECT locale FROM workspaces") is None
    assert scalar(blank, "SELECT locale FROM users") is None
