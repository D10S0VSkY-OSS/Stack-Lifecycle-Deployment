# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Postgres row-level security: the third isolation layer.

Every tenant table answers only rows of `sld.workspace_id`, a setting each
transaction sets from the session's workspace (`set_config(..., true)`: local to
the transaction, so a pooled connection never carries it to the next request).
Unset → NULL → zero rows. The API, worker and MCP connect as a role that is not
the owner and has no BYPASSRLS; only the bootstrap uses the owner DSN.
"""

import uuid

from sqlalchemy import event, text
from sqlalchemy.engine import Connection
from sqlalchemy.engine.url import URL
from sqlalchemy.orm import Session

from src.shared_kernel.infrastructure.tenant import TENANT_TABLES

SETTING = "sld.workspace_id"
RLS_KEY = "sld.rls_workspace"
POLICY = "sld_tenant"
# Read before a workspace is known (looked up by key hash); the repositories filter it.
EXEMPT = frozenset({"api_keys"})
# Plus the branding row: read only inside a resolved workspace.
RLS_TABLES = (*(t for t in TENANT_TABLES if t not in EXEMPT), "workspace_branding")
CONDITION = f"workspace_id = NULLIF(current_setting('{SETTING}', true), '')::uuid"
_SET = text(f"SELECT set_config('{SETTING}', :ws, true)")


class RlsSetupError(RuntimeError):
    pass


def _apply(connection: Connection, workspace_id) -> None:
    if connection.dialect.name == "postgresql":
        connection.execute(_SET, {"ws": str(workspace_id)})


def scope_rows(session: Session, workspace_id: uuid.UUID) -> None:
    """From now on every transaction of this session sees only that workspace."""
    session.info[RLS_KEY] = workspace_id
    if session.in_transaction():
        _apply(session.connection(), workspace_id)


@event.listens_for(Session, "after_begin")
def _scope_transaction(session: Session, _transaction, connection: Connection) -> None:
    workspace_id = session.info.get(RLS_KEY)
    if workspace_id is not None:
        _apply(connection, workspace_id)


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _role_attributes(conn: Connection, role: str):
    return conn.execute(
        text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = :r"), {"r": role}
    ).first()


def _ensure_role(conn: Connection, app: URL) -> None:
    role = _quoted(app.username)
    if _role_attributes(conn, app.username) is None:
        password = conn.execute(text("SELECT quote_literal(:p)"), {"p": app.password}).scalar()
        conn.execute(text(f"CREATE ROLE {role} LOGIN PASSWORD {password}"))
    conn.execute(text(f"ALTER ROLE {role} NOSUPERUSER NOBYPASSRLS"))
    schema = "public"
    conn.execute(text(f"GRANT USAGE ON SCHEMA {schema} TO {role}"))
    conn.execute(
        text(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {schema} TO {role}")
    )
    conn.execute(text(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO {role}"))


def _check_role(conn: Connection, role: str) -> None:
    """Fail closed: a role that owns the tables or bypasses RLS would see every tenant."""
    attributes = _role_attributes(conn, role)
    if attributes is None or attributes.rolsuper or attributes.rolbypassrls:
        raise RlsSetupError(f"{role} must exist, not be superuser and not bypass RLS")
    owned = conn.execute(
        text("SELECT count(*) FROM pg_tables WHERE schemaname = 'public' AND tableowner = :r"),
        {"r": role},
    ).scalar()
    if owned:
        raise RlsSetupError(f"{role} owns tables; the app role must not be their owner")


def _ensure_policy(conn: Connection, table: str) -> None:
    conn.execute(text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
    conn.execute(text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
    conn.execute(text(f"DROP POLICY IF EXISTS {POLICY} ON {table}"))
    conn.execute(
        text(f"CREATE POLICY {POLICY} ON {table} USING ({CONDITION}) WITH CHECK ({CONDITION})")
    )


def _check_owner(conn: Connection) -> None:
    """The bootstrap migrates every workspace at once: its role must bypass RLS."""
    attributes = _role_attributes(conn, conn.execute(text("SELECT current_user")).scalar())
    if not (attributes.rolsuper or attributes.rolbypassrls):
        raise RlsSetupError("the owner DSN (SLD_DB_OWNER_URL) needs BYPASSRLS")


def ensure_rls(conn: Connection, app: URL) -> None:
    """Idempotent, on every start (roles outlive a dropped schema; a marker would lie):
    the app role, its grants, and one policy per tenant table."""
    if conn.dialect.name != "postgresql":
        raise RlsSetupError("row-level security needs PostgreSQL")
    _check_owner(conn)
    _ensure_role(conn, app)
    _check_role(conn, app.username)
    for table in RLS_TABLES:
        _ensure_policy(conn, table)
