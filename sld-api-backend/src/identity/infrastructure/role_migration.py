# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""P3 steps of tenancy_bootstrap: roles and bindings.

Same rules as every step: one transaction under the advisory lock, run once, any error
stops startup.
"""

import logging

from sqlalchemy import Uuid, inspect, select, text
from sqlalchemy.engine import Connection

from src.identity.domain.legacy_roles import custom_role_key
from src.identity.domain.permissions import permissions_of
from src.identity.infrastructure.legacy_access import sync_workspace, vocabulary
from src.identity.infrastructure.role_rows import ensure_system_roles, upsert_custom_role
from src.tenancy.infrastructure.legacy_rows import default_workspace_id
from src.tenancy.infrastructure.models import WorkspaceMemberRow, WorkspaceRow

log = logging.getLogger(__name__)


def add_api_key_role(conn: Connection) -> None:
    if "role_id" in {c["name"] for c in inspect(conn).get_columns("api_keys")}:
        return
    uuid_type = Uuid().compile(dialect=conn.dialect)
    conn.execute(
        text(
            f"ALTER TABLE api_keys ADD COLUMN role_id {uuid_type}"
            " REFERENCES workspace_roles (id) ON DELETE CASCADE"
        )
    )


def seed_system_roles(conn: Connection) -> None:
    workspaces = WorkspaceRow.__table__
    for workspace_id in conn.execute(select(workspaces.c.id)).scalars().all():
        ensure_system_roles(conn, workspace_id)


def migrate_custom_roles(conn: Connection) -> None:
    """Custom rows of the old global `roles` become custom roles of default."""
    workspace_id = default_workspace_id(conn)
    if workspace_id is None:
        return
    for key, (label, capabilities) in sorted(vocabulary(conn).custom.items()):
        upsert_custom_role(
            conn, workspace_id, custom_role_key(key), label, permissions_of(capabilities)
        )


def bind_members(conn: Connection) -> None:
    """Every member of default: owner flag and one binding per role and squad."""
    workspace_id = default_workspace_id(conn)
    if workspace_id is None:
        return
    members = WorkspaceMemberRow.__table__
    of_default = members.c.workspace_id == workspace_id
    before = conn.execute(select(members.c.id).where(of_default, members.c.is_owner)).all()
    sync_workspace(conn, workspace_id)
    if conn.execute(select(members.c.id).where(of_default, members.c.is_owner)).first():
        return
    # No v1 owner anywhere: keep the owners P2 named rather than lock the install out.
    log.warning("access: no v1 owner in default; keeping %d earlier owner(s)", len(before))
    kept = [row.id for row in before]
    conn.execute(members.update().where(members.c.id.in_(kept)).values(is_owner=True))
