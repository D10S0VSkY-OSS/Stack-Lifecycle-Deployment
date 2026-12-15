# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Row-level security on a real Postgres (SLD_TEST_PG_URL), as the app role.

The fixture's own user is a superuser and bypasses RLS: everything below that
matters runs through a second engine logged in as the non-owner app role.
"""

import uuid

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from config.database import Base
from src.tenancy.infrastructure.bootstrap import tenancy_bootstrap
from src.tenancy.infrastructure.rls import EXEMPT, RLS_TABLES, ensure_rls, scope_rows
from test_unit.test_tenancy_bootstrap import GLOBAL_TABLES

APP_ROLE, APP_PASSWORD = "sld_app_test", "app-pw"


@pytest.fixture
def pg(blank):
    if blank.dialect.name != "postgresql":
        pytest.skip("row-level security is Postgres only")
    tenancy_bootstrap(blank)
    app_url = blank.url.set(username=APP_ROLE, password=APP_PASSWORD)
    with blank.begin() as conn:
        ensure_rls(conn, app_url)
    with blank.begin() as conn:  # idempotent: a second start changes nothing
        ensure_rls(conn, app_url)
    app = create_engine(app_url)
    yield blank, app
    app.dispose()


def _seed(owner) -> tuple[uuid.UUID, uuid.UUID]:
    a, b = uuid.uuid4(), uuid.uuid4()
    with owner.begin() as conn:
        for ws, slug in ((a, "a"), (b, "b")):
            conn.execute(
                text(
                    "INSERT INTO workspaces (id, slug, name, status, created_at)"
                    " VALUES (:id, :slug, :slug, 'active', now())"
                ),
                {"id": ws, "slug": slug},
            )
            conn.execute(
                text("INSERT INTO stacks (workspace_id, stack_name) VALUES (:ws, 'same-name')"),
                {"ws": ws},
            )
    return a, b


def _count(conn) -> int:
    return conn.execute(text("SELECT count(*) FROM stacks")).scalar()


def test_the_app_role_sees_nothing_without_context_and_one_tenant_with_it(pg):
    owner, app = pg
    a, b = _seed(owner)
    with app.connect() as conn:
        assert _count(conn) == 0  # unset context = 0 rows
        conn.execute(text("SELECT set_config('sld.workspace_id', '', true)"))
        assert _count(conn) == 0  # a pooled '' never fails the cast
    with app.begin() as conn:
        conn.execute(text("SELECT set_config('sld.workspace_id', :ws, true)"), {"ws": str(a)})
        assert _count(conn) == 1
        assert conn.execute(text("UPDATE stacks SET branch = 'x'")).rowcount == 1
    with pytest.raises(DBAPIError):  # WITH CHECK: no row planted in another tenant
        with app.begin() as conn:
            conn.execute(text("SELECT set_config('sld.workspace_id', :ws, true)"), {"ws": str(a)})
            conn.execute(
                text("INSERT INTO stacks (workspace_id, stack_name) VALUES (:ws, 'planted')"),
                {"ws": b},
            )


def test_a_scoped_session_keeps_its_tenant_across_commits(pg):
    owner, app = pg
    a, _ = _seed(owner)
    with Session(app) as session:
        scope_rows(session, a)
        assert _count(session) == 1
        session.commit()  # set_config(..., true) ended with the transaction
        assert _count(session) == 1  # and after_begin set it again


def test_the_app_role_is_neither_owner_nor_bypassing(pg):
    owner, _ = pg
    with owner.connect() as conn:
        row = conn.execute(
            text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = :r"),
            {"r": APP_ROLE},
        ).one()
        assert not row.rolsuper and not row.rolbypassrls
        forced = conn.execute(
            text("SELECT relname FROM pg_class WHERE relforcerowsecurity AND relrowsecurity")
        ).scalars()
        assert set(RLS_TABLES) <= set(forced)


def test_every_table_with_a_workspace_is_under_a_policy_or_declared_exempt(sqlite_engine):
    with_workspace = {
        table.name for table in Base.metadata.sorted_tables if "workspace_id" in table.c
    }
    uncovered = with_workspace - set(RLS_TABLES) - EXEMPT - GLOBAL_TABLES
    assert not uncovered, f"add a policy or declare why not: {uncovered}"
    assert inspect(sqlite_engine)  # every model imported
