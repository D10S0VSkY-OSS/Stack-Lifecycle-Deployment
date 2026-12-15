# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""After a v1 write to users.role / users.squad or to the `roles` catalogue, the
bindings of the request's workspace follow (and every replica drops its policy)."""

from sqlalchemy import delete
from sqlalchemy.orm import Session

from src.identity.domain.legacy_roles import custom_role_key
from src.identity.infrastructure import v1_access
from src.identity.infrastructure.legacy_access import sync_member, sync_workspace, vocabulary
from src.identity.infrastructure.models import WorkspaceRoleRow
from src.tenancy.infrastructure.legacy_rows import default_workspace_id


def resync_user(db: Session, user, previous_roles) -> None:
    workspace_id = v1_access.bound_workspace(db)
    if workspace_id is None:
        return
    conn = db.connection()
    vocab = vocabulary(conn)
    sync_member(conn, workspace_id, user.id, user.role, user.squad, vocab, previous_roles)
    db.commit()
    v1_access.invalidate(db)


def resync_role(db: Session, key: str, deleted: bool = False) -> None:
    """A v1 role changed: its mirror and its holders' bindings follow."""
    workspace_id = v1_access.bound_workspace(db)
    conn = db.connection()
    if workspace_id is None or workspace_id != default_workspace_id(conn):
        return  # the catalogue is global: it only ever mirrors into default
    if deleted:  # its bindings, keys and invitations go with it (FK cascade)
        conn.execute(
            delete(WorkspaceRoleRow.__table__).where(
                WorkspaceRoleRow.workspace_id == workspace_id,
                WorkspaceRoleRow.key == custom_role_key(key),
                WorkspaceRoleRow.is_system.is_(False),
            )
        )
    sync_workspace(conn, workspace_id, holding=key)
    db.commit()
    v1_access.invalidate(db)
