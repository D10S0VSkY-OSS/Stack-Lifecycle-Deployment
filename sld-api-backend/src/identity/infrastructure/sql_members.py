# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Members of one workspace and their role bindings."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from src.assistant.infrastructure import mcp_tokens
from src.identity.infrastructure.models import RoleBindingRow, WorkspaceRoleRow
from src.shared_kernel.domain.errors import ConflictError, ValidationFailedError
from src.shared_kernel.domain.pagination import PageRequest
from src.tenancy.infrastructure.models import WorkspaceMemberRow
from src.tenancy.infrastructure.scoped import ScopedRepository
from src.users.infrastructure.models import User


def member_cursor(cursor: str | None) -> int | None:
    try:
        return int(cursor) if cursor else None
    except ValueError as err:
        raise ValidationFailedError("cursor is not valid", "INVALID_CURSOR") from err


class SqlMembers(ScopedRepository):
    model = WorkspaceMemberRow

    def page(self, request: PageRequest) -> list[tuple[WorkspaceMemberRow, User]]:
        query = (
            self._db.query(WorkspaceMemberRow, User)
            .join(User, User.id == WorkspaceMemberRow.user_id)
            .filter(WorkspaceMemberRow.workspace_id == self.workspace_id)
        )
        after = member_cursor(request.cursor)
        if after is not None:
            query = query.filter(WorkspaceMemberRow.id > after)
        rows = query.order_by(WorkspaceMemberRow.id).limit(request.limit + 1)
        return [tuple(r) for r in rows]

    def find(self, member_id: str) -> tuple[WorkspaceMemberRow, User] | None:
        if not member_id.isdigit():
            return None
        found = (
            self._db.query(WorkspaceMemberRow, User)
            .join(User, User.id == WorkspaceMemberRow.user_id)
            .filter(
                WorkspaceMemberRow.workspace_id == self.workspace_id,
                WorkspaceMemberRow.id == int(member_id),
            )
            .first()
        )
        return tuple(found) if found else None

    def of_user(self, user_id: int) -> WorkspaceMemberRow | None:
        return self._query().filter(WorkspaceMemberRow.user_id == user_id).first()

    def owners(self) -> int:
        return self._query().filter(WorkspaceMemberRow.is_owner.is_(True)).count()

    def bindings(self, member_ids: list[int]) -> dict[int, list[tuple[RoleBindingRow, str]]]:
        rows = self._db.execute(
            select(RoleBindingRow, WorkspaceRoleRow.key)
            .join(WorkspaceRoleRow, WorkspaceRoleRow.id == RoleBindingRow.role_id)
            .where(RoleBindingRow.member_id.in_(member_ids))
            .order_by(RoleBindingRow.id)
        )
        found: dict[int, list[tuple[RoleBindingRow, str]]] = {m: [] for m in member_ids}
        for binding, key in rows:
            found[binding.member_id].append((binding, key))
        return found

    def binding(self, member_id: int, binding_id: str) -> RoleBindingRow | None:
        if not binding_id.isdigit():
            return None
        return (
            self._db.query(RoleBindingRow)
            .filter(RoleBindingRow.member_id == member_id, RoleBindingRow.id == int(binding_id))
            .first()
        )

    def bind(
        self, member_id: int, role_id: uuid.UUID, project_id, environment_id
    ) -> RoleBindingRow:
        row = RoleBindingRow(
            member_id=member_id,
            role_id=role_id,
            project_id=project_id,
            environment_id=environment_id,
        )
        duplicate = select(func.count()).where(
            RoleBindingRow.member_id == member_id,
            RoleBindingRow.role_id == role_id,
            RoleBindingRow.project_id.is_(None)
            if project_id is None
            else RoleBindingRow.project_id == project_id,
            RoleBindingRow.environment_id.is_(None)
            if environment_id is None
            else RoleBindingRow.environment_id == environment_id,
        )
        if self._db.execute(duplicate).scalar():
            raise ConflictError("the member already holds that role there", "BINDING_EXISTS")
        try:
            self._db.add(row)
            self._db.commit()
        except IntegrityError as err:
            self._db.rollback()
            raise ConflictError(
                "the member already holds that role there", "BINDING_EXISTS"
            ) from err
        return row

    def join(self, user_id: int) -> WorkspaceMemberRow:
        """Flushed, not committed: the caller adds the first binding in the same commit."""
        row = WorkspaceMemberRow(user_id=user_id, is_owner=False)
        self._add(row)
        self._db.flush()
        return row

    def delete(self, row) -> None:
        if isinstance(row, WorkspaceMemberRow):  # their personal MCP tokens leave with them
            mcp_tokens.revoke_all_of(self._db.connection(), row.user_id, row.workspace_id)
        self._db.delete(row)
        self._db.commit()

    def save(self) -> None:
        self._db.commit()
