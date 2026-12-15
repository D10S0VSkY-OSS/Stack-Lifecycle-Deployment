# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Squads become projects.

Every step works on the one transaction tenancy_bootstrap holds under its lock, and is
safe to run on a database where a previous attempt rolled back.
"""

import json
import logging

from sqlalchemy import Text, Uuid, cast, distinct, inspect, select, text
from sqlalchemy.engine import Connection

from config.database import Base
from src.shared_kernel.infrastructure.tenant import (
    ENVIRONMENT_TABLES,
    JSON_SQUAD_COLUMNS,
    PROJECT_TABLES,
    PROVIDER_TABLES,
    TENANT_TABLES,
)
from src.tenancy.domain.project import ALL_SQUADS, squad_names
from src.tenancy.domain.workspace import is_legacy_owner
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.models import WorkspaceMemberRow

log = logging.getLogger(__name__)

# Columns this phase adds to existing tables: (table, column, SQL type).
_NEW_COLUMNS = (
    *((t, "project_id", "UUID REFERENCES projects (id)") for t in PROJECT_TABLES),
    *((t, "environment_id", "UUID REFERENCES environments (id)") for t in ENVIRONMENT_TABLES),
    ("deployments", "state_key", "VARCHAR(300)"),
    ("stacks", "project_ids", "JSON"),
)


def add_project_columns(conn: Connection) -> None:
    inspector = inspect(conn)
    uuid_type = Uuid().compile(dialect=conn.dialect)
    for table, column, sql_type in _NEW_COLUMNS:
        if column in {c["name"] for c in inspector.get_columns(table)}:
            continue
        conn.execute(
            text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type.replace('UUID', uuid_type)}")
        )
        if column.endswith("_id"):  # as the models index them; JSON cannot be indexed
            conn.execute(
                text(f"CREATE INDEX IF NOT EXISTS ix_{table}_{column} ON {table} ({column})")
            )


def _string_values(conn: Connection, table: str, column: str) -> set[str]:
    col = Base.metadata.tables[table].c[column]
    return {v for v in conn.execute(select(distinct(col))).scalars() if v is not None}


def _json_values(conn: Connection, table: str, column: str) -> set[str]:
    """JSON has no equality in Postgres: DISTINCT on its text, then parse."""
    col = Base.metadata.tables[table].c[column]
    raw = conn.execute(select(distinct(cast(col, Text)))).scalars()
    return {name for value in raw if value for name in squad_names(json.loads(value))}


def legacy_squads(conn: Connection) -> set[str]:
    sources = (*PROJECT_TABLES, *PROVIDER_TABLES)
    found = {n for t in sources for v in _string_values(conn, t, "squad") for n in squad_names(v)}
    return found | {n for t, c in JSON_SQUAD_COLUMNS for n in _json_values(conn, t, c)}


def legacy_environments(conn: Connection) -> set[str]:
    sources = (*ENVIRONMENT_TABLES, *PROVIDER_TABLES)
    return {v for t in sources for v in _string_values(conn, t, "environment") if v.strip()}


def create_projects(conn: Connection) -> None:
    workspace_id = legacy_rows.default_workspace_id(conn)
    if workspace_id is None:
        return
    for squad in sorted(legacy_squads(conn) - {ALL_SQUADS}):
        legacy_rows.ensure_project(conn, workspace_id, squad)


def create_environments(conn: Connection) -> None:
    workspace_id = legacy_rows.default_workspace_id(conn)
    if workspace_id is None:
        return
    for name in sorted(legacy_environments(conn)):
        legacy_rows.ensure_environment(conn, workspace_id, name)


def backfill_ids(conn: Connection) -> None:
    """Rows with no workspace go to default; then squad -> project, environment -> id."""
    workspace_id = legacy_rows.default_workspace_id(conn)
    for table in TENANT_TABLES if workspace_id else ():
        rows = Base.metadata.tables[table]
        conn.execute(
            rows.update().where(rows.c.workspace_id.is_(None)).values(workspace_id=workspace_id)
        )
    for table in PROJECT_TABLES:
        legacy_rows.fill_project_ids(conn, Base.metadata.tables[table])
    for table in ENVIRONMENT_TABLES:
        legacy_rows.fill_environment_ids(conn, Base.metadata.tables[table])
    legacy_rows.fill_stack_projects(conn)


def join_members(conn: Connection) -> None:
    """Every non-pending user joins default; owner or an admin role makes an owner.

    Role bindings per squad wait for P3 (role_bindings does not exist yet).
    """
    workspace_id = legacy_rows.default_workspace_id(conn)
    if workspace_id is None:
        return
    members = WorkspaceMemberRow.__table__
    joined = set(
        conn.execute(
            select(members.c.user_id).where(members.c.workspace_id == workspace_id)
        ).scalars()
    )
    admin_keys = legacy_rows.admin_role_keys(conn)
    custom_keys = legacy_rows.custom_role_keys(conn)
    for user_id, roles in legacy_rows.users_with_roles(conn):
        if user_id in joined or "pending" in roles:
            continue
        owner = is_legacy_owner(roles, admin_keys, custom_keys)
        conn.execute(
            members.insert().values(workspace_id=workspace_id, user_id=user_id, is_owner=owner)
        )


def fill_state_keys(conn: Connection) -> None:
    """The worker's own formula (Worker.state_key), so existing state stays reachable."""
    deployments = Base.metadata.tables["deployments"]
    pending = conn.execute(
        select(
            deployments.c.id,
            deployments.c.stack_name,
            deployments.c.squad,
            deployments.c.environment,
            deployments.c.name,
        ).where(deployments.c.state_key.is_(None))
    ).all()
    for row_id, stack_name, squad, environment, name in pending:
        conn.execute(
            deployments.update()
            .where(deployments.c.id == row_id)
            .values(state_key=f"{stack_name}-{squad}-{environment}-{name}")
        )


def require_workspace(conn: Connection, tables=TENANT_TABLES) -> None:
    """workspace_id NOT NULL with its FK. SQLite (unit tests) cannot alter either."""
    if conn.dialect.name != "postgresql":
        return
    inspector = inspect(conn)
    for table in tables:
        conn.execute(text(f"ALTER TABLE {table} ALTER COLUMN workspace_id SET NOT NULL"))
        keys = inspector.get_foreign_keys(table)
        if not any(k["constrained_columns"] == ["workspace_id"] for k in keys):
            conn.execute(
                text(
                    f"ALTER TABLE {table} ADD CONSTRAINT fk_{table}_workspace"
                    " FOREIGN KEY (workspace_id) REFERENCES workspaces (id)"
                )
            )
