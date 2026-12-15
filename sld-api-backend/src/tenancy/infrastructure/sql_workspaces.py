# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspace and member storage. Workspaces are read by member user, never listed whole."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.assistant.infrastructure import workspace_credentials
from src.identity.infrastructure.role_rows import ensure_system_roles
from src.shared_kernel.domain.errors import ConflictError
from src.shared_kernel.domain.pagination import PageRequest
from src.tenancy.domain.project_term import PRESETS, ProjectTerm
from src.tenancy.domain.workspace import ACTIVE, parse_workspace_id
from src.tenancy.infrastructure.models import WorkspaceMemberRow, WorkspaceRow
from src.tenancy.infrastructure.scoped import ScopedRepository


class SqlMembers(ScopedRepository):
    model = WorkspaceMemberRow

    def of_user(self, user_id: int) -> WorkspaceMemberRow | None:
        return self._query().filter(WorkspaceMemberRow.user_id == user_id).first()

    def add(self, user_id: int, is_owner: bool) -> None:
        self._add(WorkspaceMemberRow(user_id=user_id, is_owner=is_owner))

    def set_view(self, member: WorkspaceMemberRow, view: str | None) -> None:
        member.cloud_view = view
        self._db.commit()


class SqlWorkspaces:
    def __init__(self, db: Session) -> None:
        self._db = db

    def find(self, ref: str) -> WorkspaceRow | None:
        """By id or slug; status is the caller's business."""
        workspace_id = parse_workspace_id(ref)
        column = WorkspaceRow.id if workspace_id else WorkspaceRow.slug
        return self._db.query(WorkspaceRow).filter(column == (workspace_id or ref)).first()

    def members(self, workspace_id: uuid.UUID) -> SqlMembers:
        return SqlMembers(self._db, workspace_id)

    def of_member(
        self, user_id: int, page: PageRequest, only: uuid.UUID | None = None
    ) -> list[tuple[WorkspaceRow, bool, str | None]]:
        """Active workspaces of user_id by slug (with their membership's owner flag and
        view), limit + 1 rows; only narrows to one id."""
        query = (
            self._db.query(WorkspaceRow, WorkspaceMemberRow.is_owner, WorkspaceMemberRow.cloud_view)
            .join(WorkspaceMemberRow, WorkspaceMemberRow.workspace_id == WorkspaceRow.id)
            .filter(WorkspaceMemberRow.user_id == user_id, WorkspaceRow.status == ACTIVE)
        )
        if only is not None:
            query = query.filter(WorkspaceRow.id == only)
        if page.cursor:
            query = query.filter(WorkspaceRow.slug > page.cursor)
        return [tuple(r) for r in query.order_by(WorkspaceRow.slug).limit(page.limit + 1)]

    def slug_taken(self, slug: str) -> bool:
        return self._db.query(WorkspaceRow.id).filter(WorkspaceRow.slug == slug).first() is not None

    def create(
        self, slug: str, name: str, owner_id: int, term: ProjectTerm | None = None
    ) -> WorkspaceRow:
        """The workspace and its first owner, in one commit."""
        row = WorkspaceRow(
            id=uuid.uuid4(), slug=slug, name=name, status=ACTIVE, created_by=owner_id
        )
        if term is not None:
            _set_term(row, term)
        try:
            self._db.add(row)
            self._db.flush()
            ensure_system_roles(self._db.connection(), row.id)
            workspace_credentials.ensure(self._db.connection(), row.id)
            self.members(row.id).add(owner_id, is_owner=True)
            self._db.commit()
        except IntegrityError as err:  # a concurrent create took the slug
            self._db.rollback()
            raise ConflictError(f"slug {slug} is taken", "SLUG_TAKEN") from err
        return row

    def rename(self, row: WorkspaceRow, name: str) -> WorkspaceRow:
        row.name = name
        self._db.commit()
        return row

    def save_settings(self, row: WorkspaceRow, term: ProjectTerm | None, view: str | None):
        """Each setting given is replaced; None leaves it as it is."""
        if term is not None:
            _set_term(row, term)
        if view is not None:
            row.cloud_view = view
        self._db.commit()

    def set_locale(self, row: WorkspaceRow, locale: str | None) -> None:
        row.locale = locale
        self._db.commit()


def _set_term(row: WorkspaceRow, term: ProjectTerm) -> None:
    """A preset keeps only its key: its words live in the domain, not in the row."""
    custom = term.key not in PRESETS
    row.project_term = term.key
    row.project_term_singular = term.singular if custom else None
    row.project_term_plural = term.plural if custom else None
    row.project_term_gender = term.gender if custom else None
