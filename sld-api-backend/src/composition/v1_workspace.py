# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The workspace of a v1 request.

An API key works in its own workspace. Otherwise the X-Workspace header (id or slug)
if sent, else the caller's only workspace; a member of several gets 409. v1 knew one
tenant, so a non-pending user with no workspace joins `default` (step 8 of the
migration, for users created after it), which a fresh install creates on first use.
"""

import uuid
from collections.abc import Callable

from fastapi import HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.assistant.infrastructure import workspace_credentials
from src.dashboards.application.insight import seed_insight
from src.dashboards.infrastructure.sql_dashboards import SqlCharts, SqlDashboards
from src.identity.infrastructure.legacy_access import sync_member, vocabulary
from src.identity.infrastructure.role_rows import ensure_system_roles
from src.identity.infrastructure.v1_access import attach, invalidate
from src.tenancy.domain.workspace import ACTIVE
from src.tenancy.infrastructure.legacy_rows import (
    DEFAULT_SLUG,
    default_workspace_id,
    pin_default,
)
from src.tenancy.infrastructure.models import WorkspaceMemberRow, WorkspaceRow
from src.tenancy.infrastructure.sql_workspaces import SqlWorkspaces
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.users.infrastructure import repositories as users

WORKSPACE_HEADER = "x-workspace"


def _hidden() -> HTTPException:
    return HTTPException(status_code=404, detail="Workspace not found")


def _active_member(db: Session, user_id: int, workspace: WorkspaceRow | None) -> uuid.UUID:
    if workspace is None or workspace.status != ACTIVE:
        raise _hidden()
    if SqlWorkspaces(db).members(workspace.id).of_user(user_id) is None:
        raise _hidden()
    return workspace.id


def _memberships(db: Session, user_id: int) -> list[uuid.UUID]:
    rows = (
        db.query(WorkspaceRow.id)
        .join(WorkspaceMemberRow, WorkspaceMemberRow.workspace_id == WorkspaceRow.id)
        .filter(WorkspaceMemberRow.user_id == user_id, WorkspaceRow.status == ACTIVE)
        .limit(2)
    )
    return [row.id for row in rows]


def seed_workspace(db: Session, workspace_id: uuid.UUID) -> None:
    """What every v1 workspace starts with: the insight dashboard."""
    bind_workspace(db, workspace_id)
    seed_insight(SqlDashboards(db), SqlCharts(db))


def default_workspace(db: Session) -> uuid.UUID:
    """The v1 tenant; a fresh install creates it on first use."""
    found = default_workspace_id(db.connection())
    if found:
        return found
    row = WorkspaceRow(id=uuid.uuid4(), slug=DEFAULT_SLUG, name="Default", status=ACTIVE)
    db.add(row)
    db.flush()
    pin_default(db.connection(), row.id)
    ensure_system_roles(db.connection(), row.id)
    workspace_credentials.ensure(db.connection(), row.id)
    seed_workspace(db, row.id)
    return row.id


def _join_default(db: Session, user) -> list[uuid.UUID]:
    """Owner flag and bindings from the user's v1 roles and squads."""
    try:
        workspace_id = default_workspace(db)
        db.add(WorkspaceMemberRow(workspace_id=workspace_id, user_id=user.id, is_owner=False))
        db.flush()
        conn = db.connection()
        sync_member(conn, workspace_id, user.id, user.role, user.squad, vocabulary(conn))
        db.commit()
        invalidate(db, workspace_id)
    except IntegrityError:  # a concurrent request created the workspace or the membership
        db.rollback()
    return _memberships(db, user.id)


def house_newcomer(db: Session, user_id: int) -> None:
    """An approved user with no workspace joins `default`, as v1 did on any call."""
    user = users.get_user_by_id(db, id=user_id)
    if user is not None and not _memberships(db, user.id) and not users.is_pending(db, user):
        _join_default(db, user)


def _only_workspace(db: Session, user) -> uuid.UUID | None:
    found = _memberships(db, user.id)
    if not found and not users.is_pending(db, user):
        found = _join_default(db, user)
    if len(found) > 1:
        raise HTTPException(
            status_code=409,
            detail="WORKSPACE_REQUIRED: you belong to several workspaces, send X-Workspace",
        )
    return found[0] if found else None


def _own(db: Session, user, workspace_id, header: str | None) -> uuid.UUID:
    """A key or a delegation works in its own workspace only; naming another is a 404."""
    workspace = db.get(WorkspaceRow, workspace_id)
    named = SqlWorkspaces(db).find(header) if header else workspace
    if named is None or workspace is None or named.id != workspace.id:
        raise _hidden()
    return _active_member(db, user.id, workspace)


def _decider_of(request: Request):
    """The app's access decider; a request without one (tests) is granted nothing."""
    app = getattr(request, "app", None)
    return getattr(getattr(app, "state", None), "access", None)


def resolve_v1_workspace(db: Session, request: Request, user, key=None) -> None:
    """Bind the request session to the caller's workspace; None (pending) sees nothing."""
    attach(db, _decider_of(request))
    header = request.headers.get(WORKSPACE_HEADER)
    if key is not None:
        workspace_id = _own(db, user, key.workspace_id, header)
    elif header:
        workspace_id = _active_member(db, user.id, SqlWorkspaces(db).find(header))
    else:
        workspace_id = _only_workspace(db, user)
    bind_workspace(db, workspace_id)


def resolve_delegated_workspace(db: Session, request: Request, user, workspace_id) -> None:
    """A delegated call works in the credential's workspace only, as a member of it."""
    attach(db, _decider_of(request))
    header = request.headers.get(WORKSPACE_HEADER)
    bind_workspace(db, _own(db, user, workspace_id, header))


def seed_every_workspace(session_factory: Callable[[], Session]) -> None:
    """Startup: each workspace gets its insight dashboard once (idempotent)."""
    db = session_factory()
    try:
        ids = [row.id for row in db.query(WorkspaceRow.id)]
        for workspace_id in ids:
            seed_workspace(db, workspace_id)
        db.commit()
    finally:
        db.close()
