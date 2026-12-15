# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Databases for the bootstrap tests: SQLite always, a throwaway Postgres when asked.

SLD_TEST_PG_URL must point at a container on 127.0.0.1 port 55432 to 55449: the
fixture wipes its public schema.
"""

import os

import pytest
from sqlalchemy import (
    ForeignKeyConstraint,
    MetaData,
    Table,
    UniqueConstraint,
    create_engine,
    text,
)
from sqlalchemy.engine import make_url
from sqlalchemy.pool import StaticPool

from config.database import Base
from src.tenancy.infrastructure.unique_swaps import BUDGET_UNIQUE, UNIQUES

PG_URL = os.getenv("SLD_TEST_PG_URL", "")


def _sqlite():
    return create_engine("sqlite://", poolclass=StaticPool)


def _postgres():
    url = make_url(PG_URL)
    if url.host != "127.0.0.1" or url.port not in range(55432, 55450):
        pytest.fail("SLD_TEST_PG_URL must be a throwaway Postgres on 127.0.0.1:55432-55449")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    return engine


def database(kind: str):
    """A blank engine of that kind; Postgres only when SLD_TEST_PG_URL is set."""
    if kind == "postgres" and not PG_URL:
        pytest.skip("set SLD_TEST_PG_URL to run against Postgres")
    return _postgres() if kind == "postgres" else _sqlite()


TENANCY_TABLES = {
    "workspaces",
    "workspace_members",
    "projects",
    "environments",
    "workspace_roles",
    "role_bindings",
    "invitations",
    "cloud_accounts",
    "cloud_account_bindings",
    "workspace_branding",
    "workspace_pins",
    "assistant_credentials",
}
NEW_COLUMNS = {
    "workspace_id",
    "project_id",
    "environment_id",
    "state_key",
    "project_ids",
    "role_id",
}


def _old_constraints(table: str) -> list:
    """The global uniques (and the FK on one of them) step p6_01 swaps."""
    found = [UniqueConstraint(*UNIQUES[table][0])] if table in UNIQUES else []
    if table == "budgets":
        found.append(UniqueConstraint(*BUDGET_UNIQUE[0]))
    if table == "deployments":
        found.append(ForeignKeyConstraint(["stack_name"], ["stacks.stack_name"]))
    return found


def old_schema(engine):
    """The schema an existing install has: no tenancy tables, no tenancy columns."""
    old = MetaData()
    for table in Base.metadata.sorted_tables:
        if table.name not in TENANCY_TABLES:
            columns = [c._copy() for c in table.columns if c.name not in NEW_COLUMNS]
            Table(table.name, old, *columns, *_old_constraints(table.name))
    old.create_all(engine)
    return old


def scalar(engine, sql):
    with engine.connect() as conn:
        return conn.execute(text(sql)).scalar()


def legacy_user(user_id, name, roles, squads):
    return {
        "id": user_id,
        "username": name,
        "password": "x",
        "fullname": name,
        "email": f"{name}@example.com",
        "role": roles,
        "squad": squads,
        "is_active": True,
    }
