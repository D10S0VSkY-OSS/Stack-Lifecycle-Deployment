# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Bootstrap steps p11: workspace settings and member preferences on existing rows.

p11_01: what each workspace calls its projects (default "project"). p11_02: the
deployments view, the workspace's default (unified) and each member's override.
p11_03: the UI language, the workspace's default and each user's own (both nullable:
null falls through to the browser's language).

On the workspaces row, not workspace_branding: the workspace list is read before any
workspace is resolved, and the branding table sits behind row-level security.
"""

from sqlalchemy import Uuid, inspect, text
from sqlalchemy.engine import Connection

COLUMNS = {
    "project_term": "VARCHAR(16) NOT NULL DEFAULT 'project'",
    "project_term_singular": "VARCHAR(24)",
    "project_term_plural": "VARCHAR(24)",
    "project_term_gender": "VARCHAR(1)",
}


def _add_columns(conn: Connection, table: str, columns: dict[str, str]) -> None:
    present = {c["name"] for c in inspect(conn).get_columns(table)}
    for name, ddl in columns.items():
        if name not in present:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


def add_project_term_columns(conn: Connection) -> None:
    _add_columns(conn, "workspaces", COLUMNS)


def add_cloud_view_columns(conn: Connection) -> None:
    _add_columns(conn, "workspaces", {"cloud_view": "VARCHAR(16) NOT NULL DEFAULT 'unified'"})
    _add_columns(conn, "workspace_members", {"cloud_view": "VARCHAR(16)"})


def add_locale_columns(conn: Connection) -> None:
    _add_columns(conn, "workspaces", {"locale": "VARCHAR(5)"})
    _add_columns(conn, "users", {"locale": "VARCHAR(5)"})


def add_invitation_environment(conn: Connection) -> None:
    """p13_01: an invitation may name one environment (nullable: none = project-wide)."""
    uuid_type = Uuid().compile(dialect=conn.dialect)
    references = "REFERENCES environments(id) ON DELETE CASCADE"
    _add_columns(conn, "invitations", {"environment_id": f"{uuid_type} {references}"})
