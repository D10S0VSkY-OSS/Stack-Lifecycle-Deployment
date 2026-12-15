# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Invitation storage: listed inside one workspace, found by token hash from anywhere."""

import uuid

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.identity.infrastructure.models import WorkspaceRoleRow
from src.identity.infrastructure.sql_members import SqlMembers
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import ConflictError
from src.shared_kernel.domain.pagination import PageRequest
from src.tenancy.domain.invitation import token_hash
from src.tenancy.infrastructure.invitation_models import InvitationRow
from src.tenancy.infrastructure.models import WorkspaceMemberRow
from src.tenancy.infrastructure.scoped import ScopedRepository
from src.users.infrastructure.models import User


class SqlInvitationInbox:
    """No workspace yet: the invitee is not a member until accepting succeeds."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def by_token(self, token: str) -> InvitationRow | None:
        rows = self._db.query(InvitationRow)
        return rows.filter(InvitationRow.token_hash == token_hash(token)).first()

    def preview_names(self, row: InvitationRow) -> tuple[str, str]:
        """The inviter's username and the role's name, for the invitee's preview."""
        inviter = self._db.query(User.username).filter(User.id == row.invited_by).scalar()
        roles = self._db.query(WorkspaceRoleRow.name)
        role = roles.filter(WorkspaceRoleRow.id == row.role_id).scalar()
        return inviter or "", role or ""

    def consume(self, row: InvitationRow) -> bool:
        """Single use, atomically: only one of two concurrent accepts sees True."""
        result = self._db.execute(
            update(InvitationRow)
            .where(InvitationRow.id == row.id, InvitationRow.accepted_at.is_(None))
            .values(accepted_at=utc_now())
        )
        return result.rowcount == 1

    def newcomers(self, workspace_id: uuid.UUID) -> SqlMembers:
        return SqlMembers(self._db, workspace_id)


class SqlInvitations(ScopedRepository):
    model = InvitationRow

    def page(self, request: PageRequest) -> list[InvitationRow]:
        query = self._query()
        if request.cursor:
            query = query.filter(InvitationRow.id > _cursor(request.cursor))
        return query.order_by(InvitationRow.id).limit(request.limit + 1).all()

    def find(self, ref: str) -> InvitationRow | None:
        invitation_id = _cursor(ref)
        return self._query().filter(InvitationRow.id == invitation_id).first()

    def is_member(self, email: str) -> bool:
        return (
            self._db.query(WorkspaceMemberRow.id)
            .join(User, User.id == WorkspaceMemberRow.user_id)
            .filter(WorkspaceMemberRow.workspace_id == self.workspace_id, User.email == email)
            .first()
            is not None
        )

    def drop_expired(self, email: str) -> None:
        """An expired, never accepted invitation no longer blocks a new one."""
        self._query().filter(
            InvitationRow.email == email,
            InvitationRow.accepted_at.is_(None),
            InvitationRow.expires_at <= utc_now(),
        ).delete(synchronize_session=False)

    def create(self, **fields) -> InvitationRow:
        row = InvitationRow(**fields)
        try:
            self._add(row)
            self._db.commit()
        except IntegrityError as err:
            self._db.rollback()
            raise ConflictError("an invitation is pending", "INVITATION_PENDING") from err
        return row

    def delete(self, row: InvitationRow) -> None:
        self._db.delete(row)
        self._db.commit()


def _cursor(value: str) -> uuid.UUID:
    """A tampered id or cursor matches nothing rather than failing."""
    try:
        return uuid.UUID(value)
    except ValueError:
        return uuid.UUID(int=(1 << 128) - 1)
