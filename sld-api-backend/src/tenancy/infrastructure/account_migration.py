# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspace columns on old tables, and step p3_05: cloud accounts join a workspace.

Accounts were global until P3; every existing one belongs to default, and the
(squad, environment) uniqueness becomes per workspace.
"""

from collections.abc import Iterable

from sqlalchemy import Uuid, inspect, text
from sqlalchemy.engine import Connection

from config.database import Base
from src.shared_kernel.infrastructure.tenant import PROVIDER_TABLES
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.squad_migration import require_workspace

OLD_KEY = ["squad", "environment"]
NEW_KEY = ["workspace_id", "squad", "environment"]


def add_workspace_columns(conn: Connection, tables: Iterable[str]) -> None:
    column_type = Uuid().compile(dialect=conn.dialect)
    inspector = inspect(conn)
    for table in tables:
        if "workspace_id" not in {c["name"] for c in inspector.get_columns(table)}:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN workspace_id {column_type}"))
        conn.execute(
            text(f"CREATE INDEX IF NOT EXISTS ix_{table}_workspace_id ON {table} (workspace_id)")
        )


def _unique_per_workspace(conn: Connection, table: str) -> None:
    """Postgres only: SQLite (unit tests) cannot alter constraints."""
    found = inspect(conn).get_unique_constraints(table)
    for old in (u for u in found if u["column_names"] == OLD_KEY):
        conn.execute(text(f'ALTER TABLE {table} DROP CONSTRAINT "{old["name"]}"'))
    if not any(u["column_names"] == NEW_KEY for u in found):
        conn.execute(
            text(
                f"ALTER TABLE {table} ADD CONSTRAINT uq_{table}_workspace_squad_environment"
                f" UNIQUE ({', '.join(NEW_KEY)})"
            )
        )


def scope_cloud_accounts(conn: Connection) -> None:
    add_workspace_columns(conn, PROVIDER_TABLES)
    workspace_id = legacy_rows.default_workspace_id(conn)
    for table in PROVIDER_TABLES if workspace_id else ():
        rows = Base.metadata.tables[table]
        conn.execute(
            rows.update().where(rows.c.workspace_id.is_(None)).values(workspace_id=workspace_id)
        )
    require_workspace(conn, PROVIDER_TABLES)
    for table in PROVIDER_TABLES if conn.dialect.name == "postgresql" else ():
        _unique_per_workspace(conn, table)


def scope_stack_forms(conn: Connection) -> None:
    """Step p4_01: stack forms arrived after P1; each takes its stack's workspace."""
    add_workspace_columns(conn, ("stack_forms",))
    conn.execute(
        text(
            "UPDATE stack_forms SET workspace_id = (SELECT s.workspace_id FROM stacks s"
            " WHERE s.id = stack_forms.stack_id) WHERE workspace_id IS NULL"
        )
    )
    require_workspace(conn, ("stack_forms",))
