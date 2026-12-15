# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Role storage, always inside one workspace."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from src.identity.infrastructure.models import RoleBindingRow, WorkspaceRoleRow
from src.shared_kernel.domain.errors import ConflictError
from src.shared_kernel.domain.pagination import PageRequest
from src.tenancy.infrastructure.invitation_models import InvitationRow
from src.tenancy.infrastructure.scoped import ScopedRepository
from src.users.infrastructure.models import ApiKey


def parse_id(ref: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(ref)
    except ValueError:
        return None


class SqlRoles(ScopedRepository):
    model = WorkspaceRoleRow

    def find(self, ref: str) -> WorkspaceRoleRow | None:
        """By id or key."""
        role_id = parse_id(ref)
        column = WorkspaceRoleRow.id if role_id else WorkspaceRoleRow.key
        return self._query().filter(column == (role_id or ref)).first()

    def page(self, request: PageRequest) -> list[WorkspaceRoleRow]:
        query = self._query()
        if request.cursor:
            query = query.filter(WorkspaceRoleRow.key > request.cursor)
        return query.order_by(WorkspaceRoleRow.key).limit(request.limit + 1).all()

    def create(self, **fields) -> WorkspaceRoleRow:
        row = WorkspaceRoleRow(**fields)
        self._add(row)
        return self._save(row)

    def update(self, row: WorkspaceRoleRow, changes: dict) -> WorkspaceRoleRow:
        for name, value in changes.items():
            setattr(row, name, value)
        return self._save(row)

    def _save(self, row: WorkspaceRoleRow) -> WorkspaceRoleRow:
        try:
            self._db.commit()
        except IntegrityError as err:
            self._db.rollback()
            raise ConflictError(f"role {row.key} exists", "ROLE_KEY_TAKEN") from err
        return row

    def in_use(self, role_id: uuid.UUID) -> bool:
        """Bound to a member, offered by a pending invitation or capping a live key."""
        checks = (
            select(func.count()).where(RoleBindingRow.role_id == role_id),
            select(func.count()).where(
                InvitationRow.role_id == role_id, InvitationRow.accepted_at.is_(None)
            ),
            select(func.count()).where(ApiKey.role_id == role_id, ApiKey.revoked.is_(False)),
        )
        return any(self._db.execute(check).scalar() for check in checks)

    def delete(self, row: WorkspaceRoleRow) -> None:
        self._db.delete(row)
        self._db.commit()
