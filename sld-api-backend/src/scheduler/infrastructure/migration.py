# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Bootstrap steps of P8: schedules run as a user, on Celery beat (decision 4).

p8_01 gives every schedule the user it acts as and every dispatcher run its occurrence.
p8_02 retires the sld-schedule bot: disabled, and out of every workspace it does not
own alone (that one is logged; an owner removes it by hand).
"""

import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection

log = logging.getLogger(__name__)

BOT_FULLNAME = "Bot sld-schedule service"  # exactly what create_init_user wrote

# Deploy schedules act as the deployment's creator (while that user exists). Any
# other schedule waits as `needs_owner` (never run) until someone with the right
# permission edits it and so becomes its owner: running it as a workspace owner
# would hand it rights nobody chose to give.
_OWNER_FROM_DEPLOYMENT = """
UPDATE schedules SET created_by = (
    SELECT u.id FROM deployments d JOIN users u ON u.id = d.user_id
    WHERE d.id = schedules.deploy_id AND d.workspace_id = schedules.workspace_id)
WHERE created_by IS NULL AND deploy_id IS NOT NULL
"""
_NEEDS_OWNER = "UPDATE schedules SET last_status = 'needs_owner' WHERE created_by IS NULL"


def _columns(conn: Connection, table: str) -> set[str]:
    return {c["name"] for c in inspect(conn).get_columns(table)}


def _add_column(conn: Connection, table: str, column: str, ddl: str) -> None:
    if column not in _columns(conn, table):
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


def add_schedule_owner_and_due(conn: Connection) -> None:
    """Idempotent: create_all made both on a fresh database."""
    _add_column(conn, "schedules", "created_by", "INTEGER REFERENCES users(id) ON DELETE SET NULL")
    _add_column(conn, "schedule_runs", "due_at", "TIMESTAMP")
    conn.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_schedule_run_due"
            " ON schedule_runs (schedule_id, due_at)"
        )
    )
    conn.execute(text(_OWNER_FROM_DEPLOYMENT))
    conn.execute(text(_NEEDS_OWNER))


def _sole_owner_workspaces(conn: Connection, user_id: int) -> set:
    rows = conn.execute(
        text(
            "SELECT m.workspace_id FROM workspace_members m WHERE m.user_id = :u AND m.is_owner"
            " AND NOT EXISTS (SELECT 1 FROM workspace_members o WHERE o.workspace_id ="
            " m.workspace_id AND o.is_owner AND o.user_id <> :u)"
        ),
        {"u": user_id},
    )
    return set(rows.scalars())


def _leave_workspaces(conn: Connection, bot_id: int) -> None:
    """Out of every workspace, except those it would leave without an owner."""
    kept = _sole_owner_workspaces(conn, bot_id)
    if kept:
        log.warning("schedule bot %s is the only owner of %s: kept", bot_id, sorted(map(str, kept)))
    members = conn.execute(
        text("SELECT id, workspace_id FROM workspace_members WHERE user_id = :u"), {"u": bot_id}
    ).all()
    leaving = [member_id for member_id, workspace_id in members if workspace_id not in kept]
    for member_id in leaving:
        conn.execute(text("DELETE FROM role_bindings WHERE member_id = :m"), {"m": member_id})
        conn.execute(text("DELETE FROM workspace_members WHERE id = :m"), {"m": member_id})


def retire_schedule_bot(conn: Connection) -> None:
    bots = conn.execute(
        text("SELECT id FROM users WHERE fullname = :f"), {"f": BOT_FULLNAME}
    ).scalars()
    for bot_id in list(bots):
        conn.execute(text("UPDATE users SET is_active = false WHERE id = :u"), {"u": bot_id})
        _leave_workspaces(conn, bot_id)
